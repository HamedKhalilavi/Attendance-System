"""
╔══════════════════════════════════════════════════════════════╗
║          FACE ATTENDANCE SYSTEM — Professional Edition       ║
║          UI/UX: Modern Dark Theme + Full Face Management     ║
╚══════════════════════════════════════════════════════════════╝
Requirements:
    pip install opencv-python face_recognition numpy Pillow
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import threading
import sqlite3
import cv2
import face_recognition
import numpy as np
import datetime as dt
import os
import shutil
import io
from PIL import Image, ImageTk, ImageDraw, ImageFilter
import base64

# ─────────────────────────── CONSTANTS ──────────────────────────
DB_PATH      = "attendance.db"
KNOWN_DIR    = "known_faces"
CAPTURE_DIR  = "captures"
TOLERANCE    = 0.50
FRAME_SKIP   = 2          # process every Nth frame for speed

os.makedirs(KNOWN_DIR,   exist_ok=True)
os.makedirs(CAPTURE_DIR, exist_ok=True)

# ───────────────────────── COLOR PALETTE ────────────────────────
C = {
    "bg":        "#0D1117",
    "surface":   "#161B22",
    "surface2":  "#21262D",
    "border":    "#30363D",
    "accent":    "#58A6FF",
    "green":     "#3FB950",
    "red":       "#F85149",
    "yellow":    "#D29922",
    "text":      "#E6EDF3",
    "text_dim":  "#8B949E",
    "text_dark": "#484F58",
    "white":     "#FFFFFF",
}

FONTS = {
    "title":   ("Segoe UI", 22, "bold"),
    "heading": ("Segoe UI", 14, "bold"),
    "body":    ("Segoe UI", 11),
    "small":   ("Segoe UI", 9),
    "mono":    ("Consolas", 10),
    "badge":   ("Segoe UI", 9, "bold"),
}

# ──────────────────────────── DATABASE ──────────────────────────
class Database:
    def __init__(self):
        self.conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self._init()

    def _init(self):
        c = self.conn.cursor()
        c.execute("""CREATE TABLE IF NOT EXISTS persons (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT UNIQUE NOT NULL,
            dept    TEXT DEFAULT '',
            added   TEXT NOT NULL
        )""")
        c.execute("""CREATE TABLE IF NOT EXISTS logs (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT NOT NULL,
            event   TEXT DEFAULT 'CHECK_IN',
            time    TEXT NOT NULL,
            date    TEXT NOT NULL
        )""")
        self.conn.commit()

    # ── persons ──
    def add_person(self, name, dept=""):
        try:
            self.conn.execute(
                "INSERT INTO persons(name,dept,added) VALUES(?,?,?)",
                (name, dept, dt.datetime.now().isoformat()))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def remove_person(self, name):
        self.conn.execute("DELETE FROM persons WHERE name=?", (name,))
        self.conn.commit()

    def get_persons(self):
        return self.conn.execute(
            "SELECT name,dept,added FROM persons ORDER BY name").fetchall()

    # ── logs ──
    def log(self, name, event="CHECK_IN"):
        now = dt.datetime.now()
        self.conn.execute(
            "INSERT INTO logs(name,event,time,date) VALUES(?,?,?,?)",
            (name, event, now.isoformat(), now.strftime("%Y-%m-%d")))
        self.conn.commit()

    def already_logged_today(self, name):
        today = dt.date.today().isoformat()
        r = self.conn.execute(
            "SELECT id FROM logs WHERE name=? AND date=? ORDER BY id DESC LIMIT 1",
            (name, today)).fetchone()
        return r is not None

    def get_logs(self, date_filter=None, name_filter=None):
        q = "SELECT name,event,time FROM logs WHERE 1=1"
        params = []
        if date_filter:
            q += " AND date=?"; params.append(date_filter)
        if name_filter:
            q += " AND name LIKE ?"; params.append(f"%{name_filter}%")
        q += " ORDER BY id DESC LIMIT 300"
        return self.conn.execute(q, params).fetchall()

    def get_today_count(self):
        today = dt.date.today().isoformat()
        r = self.conn.execute(
            "SELECT COUNT(DISTINCT name) FROM logs WHERE date=?", (today,)).fetchone()
        return r[0] if r else 0

    def get_total_persons(self):
        r = self.conn.execute("SELECT COUNT(*) FROM persons").fetchone()
        return r[0] if r else 0

# ───────────────────────── FACE ENGINE ──────────────────────────
class FaceEngine:
    def __init__(self, db: Database):
        self.db      = db
        self.lock    = threading.Lock()
        self.encs    = []
        self.names   = []
        self.reload()

    def reload(self):
        encs, names = [], []
        for fn in os.listdir(KNOWN_DIR):
            if not fn.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            path = os.path.join(KNOWN_DIR, fn)
            try:
                img  = face_recognition.load_image_file(path)
                enc  = face_recognition.face_encodings(img)
                if enc:
                    encs.append(enc[0])
                    names.append(os.path.splitext(fn)[0])
            except Exception:
                pass
        with self.lock:
            self.encs  = encs
            self.names = names

    def identify(self, frame_rgb, locs):
        with self.lock:
            if not self.encs:
                return ["Unknown"] * len(locs)
            encs = face_recognition.face_encodings(frame_rgb, locs)
            results = []
            for enc in encs:
                dists   = face_recognition.face_distance(self.encs, enc)
                idx     = int(np.argmin(dists)) if len(dists) else -1
                if idx >= 0 and dists[idx] <= TOLERANCE:
                    results.append(self.names[idx])
                else:
                    results.append("Unknown")
            return results

    def save_face(self, name: str, image_path: str) -> bool:
        """Copy / re-encode image into known_faces dir."""
        ext  = os.path.splitext(image_path)[1].lower()
        dest = os.path.join(KNOWN_DIR, f"{name}{ext}")
        try:
            img = cv2.imread(image_path)
            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            encs = face_recognition.face_encodings(img_rgb)
            if not encs:
                return False
            shutil.copy2(image_path, dest)
            self.reload()
            return True
        except Exception:
            return False

    def save_face_from_array(self, name: str, bgr_frame: np.ndarray) -> bool:
        path = os.path.join(KNOWN_DIR, f"{name}.jpg")
        try:
            rgb  = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
            encs = face_recognition.face_encodings(rgb)
            if not encs:
                return False
            cv2.imwrite(path, bgr_frame)
            self.reload()
            return True
        except Exception:
            return False

    def delete_face(self, name: str):
        for ext in (".jpg", ".jpeg", ".png"):
            p = os.path.join(KNOWN_DIR, f"{name}{ext}")
            if os.path.exists(p):
                os.remove(p)
        self.reload()

# ─────────────────────────── WIDGETS ────────────────────────────
def styled_button(parent, text, command, color=None, width=None, **kw):
    bg = color or C["accent"]
    btn = tk.Button(parent, text=text, command=command,
                    bg=bg, fg=C["white"], relief="flat",
                    font=FONTS["body"], cursor="hand2",
                    activebackground=bg, activeforeground=C["white"],
                    padx=16, pady=8, **kw)
    if width:
        btn.config(width=width)
    # hover
    def _enter(_): btn.config(bg=_lighten(bg, 20))
    def _leave(_): btn.config(bg=bg)
    btn.bind("<Enter>", _enter)
    btn.bind("<Leave>", _leave)
    return btn

def _lighten(hex_color: str, amount: int) -> str:
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    r = min(255, r + amount)
    g = min(255, g + amount)
    b = min(255, b + amount)
    return f"#{r:02x}{g:02x}{b:02x}"

def card(parent, **kw):
    f = tk.Frame(parent, bg=C["surface"], bd=0,
                 highlightbackground=C["border"],
                 highlightthickness=1, **kw)
    return f

def label(parent, text, font_key="body", color=None, **kw):
    return tk.Label(parent, text=text,
                    bg=parent.cget("bg"),
                    fg=color or C["text"],
                    font=FONTS[font_key], **kw)

# ──────────────────────────── PAGES ─────────────────────────────
class BasePage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C["bg"])
        self.app = app
        self.db  = app.db
        self.fe  = app.fe

# ═══════════════════════ DASHBOARD PAGE ═════════════════════════
class DashboardPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        # ── top bar ──
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=24, pady=(24,0))
        label(top, "🏠  Dashboard", "title").pack(side="left")
        self.clock_lbl = label(top, "", "body", C["text_dim"])
        self.clock_lbl.pack(side="right")
        self._tick()

        # ── stat cards ──
        stats = tk.Frame(self, bg=C["bg"])
        stats.pack(fill="x", padx=24, pady=20)
        stats.columnconfigure((0,1,2,3), weight=1, uniform="s")

        self._stat_card(stats, 0, "👥 Total Persons",  self.db.get_total_persons, C["accent"])
        self._stat_card(stats, 1, "✅ Today Present",  self.db.get_today_count,   C["green"])
        self._stat_card(stats, 2, "📅 Date",
                        lambda: dt.date.today().strftime("%b %d, %Y"), C["yellow"])
        self._stat_card(stats, 3, "🕐 Last Update",
                        lambda: dt.datetime.now().strftime("%H:%M"), C["text_dim"])

        # ── recent logs ──
        sec = card(self)
        sec.pack(fill="both", expand=True, padx=24, pady=(0,24))

        hdr = tk.Frame(sec, bg=C["surface"])
        hdr.pack(fill="x", padx=16, pady=12)
        label(hdr, "📋  Recent Activity", "heading").pack(side="left")
        styled_button(hdr, "↻  Refresh", self.refresh,
                      color=C["surface2"], width=10).pack(side="right")

        cols  = ("Name", "Event", "Time")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.Treeview",
                         background=C["surface"],
                         foreground=C["text"],
                         fieldbackground=C["surface"],
                         bordercolor=C["border"],
                         rowheight=32)
        style.configure("Dark.Treeview.Heading",
                         background=C["surface2"],
                         foreground=C["text_dim"],
                         relief="flat")
        style.map("Dark.Treeview",
                  background=[("selected", C["accent"])],
                  foreground=[("selected", C["white"])])

        frm = tk.Frame(sec, bg=C["surface"])
        frm.pack(fill="both", expand=True, padx=16, pady=(0,12))
        self.tree = ttk.Treeview(frm, columns=cols, show="headings",
                                  style="Dark.Treeview", height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, anchor="center")
        vsb = ttk.Scrollbar(frm, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.refresh()

    def _stat_card(self, parent, col, title, getter, accent):
        f = tk.Frame(parent, bg=C["surface"],
                     highlightbackground=C["border"],
                     highlightthickness=1)
        f.grid(row=0, column=col, padx=6, pady=4, sticky="nsew", ipady=12)
        label(f, title, "small", C["text_dim"]).pack(pady=(10,2))
        val_lbl = label(f, str(getter()), "title", accent)
        val_lbl.pack(pady=(0,10))
        # store for refresh
        if not hasattr(self, "_stat_lbls"):
            self._stat_lbls = []
        self._stat_lbls.append((val_lbl, getter))

    def refresh(self):
        if hasattr(self, "_stat_lbls"):
            for lbl, getter in self._stat_lbls:
                lbl.config(text=str(getter()))
        logs = self.db.get_logs()
        self.tree.delete(*self.tree.get_children())
        for row in logs:
            name, event, time_str = row
            try:
                t = dt.datetime.fromisoformat(time_str).strftime("%Y-%m-%d  %H:%M:%S")
            except Exception:
                t = time_str
            tag = "green" if event == "CHECK_IN" else "red"
            self.tree.insert("", "end", values=(name, event, t), tags=(tag,))
        self.tree.tag_configure("green", foreground=C["green"])
        self.tree.tag_configure("red",   foreground=C["red"])

    def _tick(self):
        self.clock_lbl.config(text=dt.datetime.now().strftime("%A, %H:%M:%S"))
        self.after(1000, self._tick)


# ═══════════════════════ CAMERA PAGE ════════════════════════════
class CameraPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.cap       = None
        self.running   = False
        self._frame_n  = 0
        self._last_res = {}   # name → last logged ts
        self._thread   = None
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=24, pady=(24,0))
        label(top, "📷  Live Recognition", "title").pack(side="left")

        # status pill
        self.status_var = tk.StringVar(value="● Stopped")
        self.status_lbl = tk.Label(top, textvariable=self.status_var,
                                   bg=C["surface2"], fg=C["red"],
                                   font=FONTS["badge"], padx=12, pady=4,
                                   relief="flat")
        self.status_lbl.pack(side="right")

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=16)
        body.columnconfigure(0, weight=3)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # ── camera feed ──
        cam_card = card(body)
        cam_card.grid(row=0, column=0, sticky="nsew", padx=(0,10))
        self.cam_lbl = tk.Label(cam_card, bg=C["surface"])
        self.cam_lbl.pack(fill="both", expand=True, padx=4, pady=4)
        self._show_placeholder()

        # ── side panel ──
        side = tk.Frame(body, bg=C["bg"])
        side.grid(row=0, column=1, sticky="nsew")

        # controls
        ctrl = card(side)
        ctrl.pack(fill="x", pady=(0,10))
        label(ctrl, "Controls", "heading").pack(pady=(12,8), padx=14, anchor="w")

        btn_fr = tk.Frame(ctrl, bg=C["surface"])
        btn_fr.pack(fill="x", padx=12, pady=(0,12))
        self.start_btn = styled_button(btn_fr, "▶  Start Camera",
                                       self.start_camera, color=C["green"])
        self.start_btn.pack(fill="x", pady=3)
        self.stop_btn  = styled_button(btn_fr, "■  Stop Camera",
                                       self.stop_camera, color=C["red"])
        self.stop_btn.pack(fill="x", pady=3)
        self.stop_btn.config(state="disabled")

        # tolerance
        tol_fr = tk.Frame(ctrl, bg=C["surface"])
        tol_fr.pack(fill="x", padx=12, pady=(0,12))
        label(tol_fr, "Tolerance", "small", C["text_dim"]).pack(anchor="w")
        self.tol_var = tk.DoubleVar(value=TOLERANCE)
        tol_scale = tk.Scale(tol_fr, from_=0.3, to=0.7,
                             resolution=0.01, orient="horizontal",
                             variable=self.tol_var,
                             bg=C["surface"], fg=C["text"],
                             troughcolor=C["surface2"],
                             highlightthickness=0, bd=0,
                             activebackground=C["accent"],
                             length=190)
        tol_scale.pack(fill="x")

        # live detections list
        det = card(side)
        det.pack(fill="both", expand=True)
        label(det, "Detected Today", "heading").pack(pady=(12,4), padx=14, anchor="w")
        self.det_list = tk.Listbox(det, bg=C["surface2"], fg=C["text"],
                                   font=FONTS["body"], bd=0,
                                   highlightthickness=0,
                                   selectbackground=C["accent"])
        self.det_list.pack(fill="both", expand=True, padx=12, pady=(0,12))

    def _show_placeholder(self):
        ph = Image.new("RGB", (640, 480), C["surface"])
        draw = ImageDraw.Draw(ph)
        draw.text((240, 220), "No Camera Feed", fill=C["text_dim"])
        self._set_frame(ph)

    def _set_frame(self, pil_img):
        img = ImageTk.PhotoImage(pil_img)
        self.cam_lbl.config(image=img)
        self.cam_lbl.image = img

    def start_camera(self):
        if self.running:
            return
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            messagebox.showerror("Error", "Cannot open camera!")
            return
        self.running = True
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_var.set("● Running")
        self.status_lbl.config(fg=C["green"])
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop_camera(self):
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_var.set("● Stopped")
        self.status_lbl.config(fg=C["red"])
        self._show_placeholder()

    def _loop(self):
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                break
            self._frame_n += 1
            frame_disp = frame.copy()

            if self._frame_n % FRAME_SKIP == 0:
                small   = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
                rgb     = np.ascontiguousarray(small[:, :, ::-1])
                locs    = face_recognition.face_locations(rgb)
                scale   = 2
                locs_full = [(t*scale, r*scale, b*scale, l*scale)
                             for (t, r, b, l) in locs]
                names = self.fe.identify(rgb, locs)

                tol = self.tol_var.get()
                for (top, right, bottom, left), name in zip(locs_full, names):
                    color = (63, 185, 80) if name != "Unknown" else (248, 81, 73)
                    cv2.rectangle(frame_disp, (left, top), (right, bottom), color, 2)
                    cv2.rectangle(frame_disp, (left, bottom-28), (right, bottom), color, -1)
                    cv2.putText(frame_disp, name,
                                (left+6, bottom-8),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1)

                    if name != "Unknown":
                        last = self._last_res.get(name)
                        now  = dt.datetime.now()
                        if last is None or (now - last).total_seconds() > 60:
                            if not self.db.already_logged_today(name):
                                self.db.log(name)
                                self._last_res[name] = now
                                self.after(0, self._update_det_list)
                                # optional: save capture
                                cap_path = os.path.join(
                                    CAPTURE_DIR,
                                    f"{name}_{now.strftime('%Y%m%d_%H%M%S')}.jpg")
                                cv2.imwrite(cap_path, frame)

            rgb_disp = cv2.cvtColor(frame_disp, cv2.COLOR_BGR2RGB)
            pil_img  = Image.fromarray(rgb_disp).resize((620, 460))
            self.after(0, self._set_frame, pil_img)

        self.after(0, self._show_placeholder)

    def _update_det_list(self):
        today = dt.date.today().isoformat()
        logs  = self.db.get_logs(date_filter=today)
        seen  = list(dict.fromkeys(r[0] for r in logs))  # unique, ordered
        self.det_list.delete(0, "end")
        for name in seen:
            self.det_list.insert("end", f"  ✓  {name}")

    def on_hide(self):
        self.stop_camera()


# ═══════════════════════ ADD PERSON PAGE ════════════════════════
class AddPersonPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._cap_running = False
        self._preview_cap = None
        self._last_frame  = None
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=24, pady=(24,0))
        label(top, "➕  Add New Person", "title").pack(side="left")

        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=16)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # ── left: form ──
        left = card(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,10))
        label(left, "Person Details", "heading").pack(pady=(16,12), padx=20, anchor="w")

        form = tk.Frame(left, bg=C["surface"])
        form.pack(fill="x", padx=20)

        # Name
        label(form, "Full Name *", "small", C["text_dim"]).pack(anchor="w", pady=(8,2))
        self.name_var = tk.StringVar()
        name_entry = tk.Entry(form, textvariable=self.name_var,
                              bg=C["surface2"], fg=C["text"],
                              insertbackground=C["text"],
                              relief="flat", font=FONTS["body"],
                              highlightbackground=C["border"],
                              highlightthickness=1)
        name_entry.pack(fill="x", ipady=8)

        # Department
        label(form, "Department", "small", C["text_dim"]).pack(anchor="w", pady=(12,2))
        self.dept_var = tk.StringVar()
        dept_entry = tk.Entry(form, textvariable=self.dept_var,
                              bg=C["surface2"], fg=C["text"],
                              insertbackground=C["text"],
                              relief="flat", font=FONTS["body"],
                              highlightbackground=C["border"],
                              highlightthickness=1)
        dept_entry.pack(fill="x", ipady=8)

        # Divider
        tk.Frame(left, bg=C["border"], height=1).pack(fill="x", padx=20, pady=20)
        label(left, "Add Face Photo", "heading").pack(padx=20, anchor="w")

        methods = tk.Frame(left, bg=C["surface"])
        methods.pack(fill="x", padx=20, pady=10)

        styled_button(methods, "📁  Upload Image",
                      self._upload_image, color=C["surface2"]).pack(fill="x", pady=3)
        self.live_btn = styled_button(methods, "📷  Capture from Camera",
                      self._toggle_live, color=C["surface2"])
        self.live_btn.pack(fill="x", pady=3)
        self.snap_btn = styled_button(methods, "📸  Take Snapshot",
                      self._snapshot, color=C["yellow"])
        self.snap_btn.pack(fill="x", pady=3)
        self.snap_btn.config(state="disabled")

        tk.Frame(left, bg=C["border"], height=1).pack(fill="x", padx=20, pady=16)
        self.save_btn = styled_button(left, "💾  Save Person",
                                      self._save, color=C["green"])
        self.save_btn.pack(fill="x", padx=20, pady=(0,20))

        self.status_lbl = label(left, "", "small", C["text_dim"])
        self.status_lbl.pack(padx=20, pady=(0,12))

        # ── right: preview ──
        right = card(body)
        right.grid(row=0, column=1, sticky="nsew")
        label(right, "Face Preview", "heading").pack(pady=(16,8), padx=20, anchor="w")

        self.preview_lbl = tk.Label(right, bg=C["surface2"],
                                    text="No face loaded\n\n📷",
                                    fg=C["text_dim"], font=FONTS["body"])
        self.preview_lbl.pack(fill="both", expand=True, padx=16, pady=(0,16))

        self._loaded_image_path = None

    # ── image upload ──
    def _upload_image(self):
        path = filedialog.askopenfilename(
            title="Select Face Image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.webp")])
        if not path:
            return
        self._loaded_image_path = path
        self._stop_live()
        self._show_image(path)

    def _show_image(self, path):
        try:
            img = Image.open(path).convert("RGB")
            img.thumbnail((380, 380))
            ph  = ImageTk.PhotoImage(img)
            self.preview_lbl.config(image=ph, text="")
            self.preview_lbl.image = ph
            self._status("Image loaded ✓", C["green"])
        except Exception as e:
            self._status(f"Error: {e}", C["red"])

    # ── live capture ──
    def _toggle_live(self):
        if self._cap_running:
            self._stop_live()
        else:
            self._start_live()

    def _start_live(self):
        self._preview_cap = cv2.VideoCapture(0)
        if not self._preview_cap.isOpened():
            messagebox.showerror("Error", "Cannot open camera"); return
        self._cap_running = True
        self.live_btn.config(text="⏹  Stop Live")
        self.snap_btn.config(state="normal")
        self._live_loop()

    def _stop_live(self):
        self._cap_running = False
        if self._preview_cap:
            self._preview_cap.release()
            self._preview_cap = None
        self.live_btn.config(text="📷  Capture from Camera")
        self.snap_btn.config(state="disabled")

    def _live_loop(self):
        if not self._cap_running:
            return
        ok, frame = self._preview_cap.read()
        if ok:
            self._last_frame = frame.copy()
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            # detect & draw
            small_rgb = cv2.resize(rgb, (0,0), fx=0.5, fy=0.5)
            locs = face_recognition.face_locations(small_rgb)
            for (t,r,b,l) in locs:
                cv2.rectangle(rgb, (l*2, t*2), (r*2, b*2), (63,185,80), 2)
            pil = Image.fromarray(rgb)
            pil.thumbnail((380, 380))
            ph  = ImageTk.PhotoImage(pil)
            self.preview_lbl.config(image=ph, text="")
            self.preview_lbl.image = ph
        self.after(33, self._live_loop)

    def _snapshot(self):
        if self._last_frame is None:
            return
        self._stop_live()
        # temp save
        tmp = os.path.join(CAPTURE_DIR, "_tmp_snap.jpg")
        cv2.imwrite(tmp, self._last_frame)
        self._loaded_image_path = tmp
        self._show_image(tmp)

    # ── save ──
    def _save(self):
        name = self.name_var.get().strip()
        dept = self.dept_var.get().strip()
        if not name:
            self._status("Please enter a name!", C["red"]); return
        if not self._loaded_image_path:
            self._status("Please load a face image!", C["red"]); return

        ok = self.fe.save_face(name, self._loaded_image_path)
        if not ok:
            self._status("No face detected in image!", C["red"]); return

        added = self.db.add_person(name, dept)
        if not added:
            self._status(f"'{name}' already exists!", C["yellow"]); return

        self._status(f"✓ {name} saved successfully!", C["green"])
        self.name_var.set("")
        self.dept_var.set("")
        self._loaded_image_path = None
        self.preview_lbl.config(image="", text="No face loaded\n\n📷")
        self.app.refresh_all()

    def _status(self, msg, color=None):
        self.status_lbl.config(text=msg, fg=color or C["text_dim"])

    def on_hide(self):
        self._stop_live()


# ═══════════════════════ PERSONS PAGE ═══════════════════════════
class PersonsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=24, pady=(24,0))
        label(top, "👥  Registered Persons", "title").pack(side="left")
        styled_button(top, "↻  Refresh", self.refresh,
                      color=C["surface2"], width=10).pack(side="right")

        # search bar
        srch = tk.Frame(self, bg=C["bg"])
        srch.pack(fill="x", padx=24, pady=12)
        label(srch, "🔍 Search:", "body").pack(side="left", padx=(0,8))
        self.srch_var = tk.StringVar()
        self.srch_var.trace_add("write", lambda *_: self.refresh())
        srch_entry = tk.Entry(srch, textvariable=self.srch_var,
                              bg=C["surface2"], fg=C["text"],
                              insertbackground=C["text"],
                              relief="flat", font=FONTS["body"],
                              highlightbackground=C["border"],
                              highlightthickness=1, width=28)
        srch_entry.pack(side="left", ipady=7)

        # table
        tbl = card(self)
        tbl.pack(fill="both", expand=True, padx=24, pady=(0,24))

        cols = ("Name", "Department", "Registered On", "Actions")
        self.tree = ttk.Treeview(tbl, columns=cols, show="headings",
                                  style="Dark.Treeview", height=18)
        for c in cols:
            self.tree.heading(c, text=c)
        self.tree.column("Name",          width=200)
        self.tree.column("Department",    width=160)
        self.tree.column("Registered On", width=200)
        self.tree.column("Actions",       width=100)
        vsb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8,0), pady=8)
        vsb.pack(side="right", fill="y", pady=8, padx=(0,8))
        self.tree.bind("<Double-1>", self._on_double_click)

        label(tbl, "Double-click a row to delete", "small", C["text_dark"]).pack(pady=(0,8))
        self.refresh()

    def refresh(self):
        srch = self.srch_var.get().lower() if hasattr(self, "srch_var") else ""
        persons = self.db.get_persons()
        self.tree.delete(*self.tree.get_children())
        for name, dept, added in persons:
            if srch and srch not in name.lower() and srch not in dept.lower():
                continue
            try:
                t = dt.datetime.fromisoformat(added).strftime("%Y-%m-%d %H:%M")
            except Exception:
                t = added
            self.tree.insert("", "end", values=(name, dept or "—", t, "🗑 Delete"))

    def _on_double_click(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        name = self.tree.item(sel[0])["values"][0]
        if not messagebox.askyesno("Delete", f"Delete '{name}' and their face data?"):
            return
        self.db.remove_person(name)
        self.fe.delete_face(name)
        self.refresh()


# ═══════════════════════ REPORTS PAGE ═══════════════════════════
class ReportsPage(BasePage):
    def __init__(self, master, app):
        super().__init__(master, app)
        self._build()

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=24, pady=(24,0))
        label(top, "📊  Attendance Reports", "title").pack(side="left")

        # filters
        flt = tk.Frame(self, bg=C["bg"])
        flt.pack(fill="x", padx=24, pady=12)

        label(flt, "Date:").pack(side="left", padx=(0,6))
        self.date_var = tk.StringVar(value=dt.date.today().isoformat())
        date_e = tk.Entry(flt, textvariable=self.date_var,
                          bg=C["surface2"], fg=C["text"],
                          insertbackground=C["text"], relief="flat",
                          font=FONTS["body"],
                          highlightbackground=C["border"],
                          highlightthickness=1, width=14)
        date_e.pack(side="left", ipady=7)

        label(flt, "  Name:").pack(side="left", padx=(12,6))
        self.name_var = tk.StringVar()
        name_e = tk.Entry(flt, textvariable=self.name_var,
                          bg=C["surface2"], fg=C["text"],
                          insertbackground=C["text"], relief="flat",
                          font=FONTS["body"],
                          highlightbackground=C["border"],
                          highlightthickness=1, width=18)
        name_e.pack(side="left", ipady=7)

        styled_button(flt, "🔍  Filter", self.refresh,
                      color=C["accent"], width=10).pack(side="left", padx=12)
        styled_button(flt, "📤  Export CSV", self._export,
                      color=C["surface2"], width=12).pack(side="left")

        tbl = card(self)
        tbl.pack(fill="both", expand=True, padx=24, pady=(0,24))

        cols = ("Name", "Event", "Timestamp")
        self.tree = ttk.Treeview(tbl, columns=cols, show="headings",
                                  style="Dark.Treeview", height=20)
        for c in cols:
            self.tree.heading(c, text=c)
        vsb = ttk.Scrollbar(tbl, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(8,0), pady=8)
        vsb.pack(side="right", fill="y", pady=8, padx=(0,8))
        self.refresh()

    def refresh(self):
        date  = self.date_var.get().strip() or None
        name  = self.name_var.get().strip() or None
        logs  = self.db.get_logs(date_filter=date, name_filter=name)
        self.tree.delete(*self.tree.get_children())
        for row in logs:
            n, ev, ts = row
            try:
                t = dt.datetime.fromisoformat(ts).strftime("%Y-%m-%d  %H:%M:%S")
            except Exception:
                t = ts
            tag = "green" if ev == "CHECK_IN" else "red"
            self.tree.insert("", "end", values=(n, ev, t), tags=(tag,))
        self.tree.tag_configure("green", foreground=C["green"])
        self.tree.tag_configure("red",   foreground=C["red"])

    def _export(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            initialfile=f"attendance_{dt.date.today()}.csv")
        if not path:
            return
        date = self.date_var.get().strip() or None
        name = self.name_var.get().strip() or None
        logs = self.db.get_logs(date_filter=date, name_filter=name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("Name,Event,Timestamp\n")
            for row in logs:
                f.write(",".join(row) + "\n")
        messagebox.showinfo("Exported", f"Saved to:\n{path}")


# ══════════════════════════ MAIN APP ════════════════════════════
class AttendanceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Face Attendance System")
        self.geometry("1200x760")
        self.minsize(900, 620)
        self.configure(bg=C["bg"])
        self.protocol("WM_DELETE_WINDOW", self._quit)

        self.db = Database()
        self.fe = FaceEngine(self.db)

        self._build_layout()
        self._pages: dict[str, BasePage] = {}
        self._active = None
        self._nav_btns = {}

        nav_items = [
            ("dashboard", "🏠  Dashboard",    DashboardPage),
            ("camera",    "📷  Live Camera",  CameraPage),
            ("add",       "➕  Add Person",   AddPersonPage),
            ("persons",   "👥  Persons",      PersonsPage),
            ("reports",   "📊  Reports",      ReportsPage),
        ]
        for key, label_text, PageClass in nav_items:
            self._add_nav(key, label_text, PageClass)
            self._pages[key] = PageClass(self.content, self)
            self._pages[key].place(relwidth=1, relheight=1)

        self.show_page("dashboard")

    # ── layout skeleton ──
    def _build_layout(self):
        # sidebar
        self.sidebar = tk.Frame(self, bg=C["surface"], width=220)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # logo
        logo_fr = tk.Frame(self.sidebar, bg=C["surface"])
        logo_fr.pack(fill="x", pady=(24, 4))
        tk.Label(logo_fr, text="👁", bg=C["surface"], fg=C["accent"],
                 font=("Segoe UI", 28)).pack()
        tk.Label(logo_fr, text="Attendance", bg=C["surface"], fg=C["text"],
                 font=FONTS["heading"]).pack()
        tk.Label(logo_fr, text="System Pro", bg=C["surface"], fg=C["text_dim"],
                 font=FONTS["small"]).pack(pady=(0,20))
        tk.Frame(self.sidebar, bg=C["border"], height=1).pack(fill="x", padx=12, pady=4)

        # nav container
        self.nav_frame = tk.Frame(self.sidebar, bg=C["surface"])
        self.nav_frame.pack(fill="x", pady=8)

        # bottom version
        tk.Label(self.sidebar, text="v2.0  •  Face ID", bg=C["surface"],
                 fg=C["text_dark"], font=FONTS["small"]).pack(side="bottom", pady=12)

        # content area
        self.content = tk.Frame(self, bg=C["bg"])
        self.content.pack(side="right", fill="both", expand=True)

    def _add_nav(self, key, label_text, PageClass):
        btn = tk.Button(self.nav_frame,
                        text=f"  {label_text}",
                        bg=C["surface"], fg=C["text_dim"],
                        font=FONTS["body"], relief="flat",
                        anchor="w", padx=16, pady=11,
                        cursor="hand2",
                        activebackground=C["surface2"],
                        activeforeground=C["text"],
                        command=lambda k=key: self.show_page(k))
        btn.pack(fill="x", padx=8, pady=1)
        self._nav_btns[key] = btn

    def show_page(self, key: str):
        # notify old page
        if self._active and hasattr(self._pages[self._active], "on_hide"):
            self._pages[self._active].on_hide()

        # update nav highlight
        for k, btn in self._nav_btns.items():
            if k == key:
                btn.config(bg=C["surface2"], fg=C["text"])
            else:
                btn.config(bg=C["surface"], fg=C["text_dim"])

        self._pages[key].lift()
        self._active = key

        # refresh on show
        if hasattr(self._pages[key], "refresh"):
            self._pages[key].refresh()

    def refresh_all(self):
        for page in self._pages.values():
            if hasattr(page, "refresh"):
                try:
                    page.refresh()
                except Exception:
                    pass

    def _quit(self):
        for page in self._pages.values():
            if hasattr(page, "on_hide"):
                page.on_hide()
        self.destroy()


# ─────────────────────────── ENTRY ──────────────────────────────
if __name__ == "__main__":
    app = AttendanceApp()
    app.mainloop()
    
    
    

