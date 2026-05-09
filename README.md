<div align="center">

# 👁 Face Attendance System
### Professional Edition v2.0

*Real-time facial recognition · Automatic attendance logging · Modern dark UI*

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.8%2B-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=for-the-badge)

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Screenshots](#-screenshots)
- [Tech Stack](#-tech-stack)
- [Installation](#-installation)
- [Usage](#-usage)
- [File Structure](#-file-structure)
- [Database Schema](#-database-schema)
- [Configuration](#-configuration)
- [Troubleshooting](#-troubleshooting)
- [License](#-license)

---

## 🧠 Overview

**Face Attendance System** is a fully offline, professional-grade desktop application that automates attendance tracking using real-time facial recognition. No cloud, no subscription — everything runs locally on your machine.

The system identifies registered individuals through your webcam, logs their attendance into a local SQLite database, and presents the data through a clean, modern dark-themed interface built with tkinter.

> Perfect for schools, offices, labs, or any environment requiring reliable presence tracking without manual input.

---

## ✨ Features

### 🏠 Dashboard
- Live stats: total registered persons, today's present count, date & time clock
- Color-coded activity feed (green = check-in)
- One-click refresh

### 📷 Live Camera Recognition
- Real-time face detection and identification via webcam
- **Green** bounding box → recognized · **Red** → unknown
- Each person is logged **once per day** automatically
- Adjustable tolerance slider (`0.30 – 0.70`) for accuracy tuning
- "Detected Today" live panel on the sidebar
- Snapshots saved to `captures/` on each successful detection

### ➕ Add New Person
- **Upload** a face photo from disk (JPG, PNG, BMP, WebP)
- **Live camera** preview with snapshot button — no folder needed
- Face validation before saving (rejects photos with no face detected)
- Fields: Full Name (required) · Department (optional)

### 👥 Persons Management
- Search and filter by name or department
- Double-click any row to delete a person and remove their face data

### 📊 Reports
- Filter attendance logs by **date** and/or **name**
- Export filtered results to **CSV**
- Up to 300 entries displayed per query

---

## 🖥️ Screenshots

```
┌─────────────────────────────────────────────────────────────┐
│  👁  Attendance    │           🏠 Dashboard                  │
│  ─────────────     │  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐  │
│  🏠  Dashboard     │  │  12  │ │  7   │ │May 09│ │14:32 │  │
│  📷  Live Camera   │  │Total │ │Today │ │ Date │ │ Time │  │
│  ➕  Add Person    │  └──────┘ └──────┘ └──────┘ └──────┘  │
│  👥  Persons       │                                         │
│  📊  Reports       │  📋 Recent Activity                     │
│                    │  ┌────────────────────────────────────┐ │
│                    │  │ Alice    CHECK_IN  2026-05-09 09:01│ │
│  v2.0 · Face ID    │  │ Bob      CHECK_IN  2026-05-09 09:14│ │
└─────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Library | Version | Role |
|---|---|---|
| `face_recognition` | ≥ 1.3.0 | Face encoding & matching (dlib) |
| `opencv-python` | ≥ 4.8.0 | Webcam capture & frame processing |
| `numpy` | ≥ 1.24.0 | Array operations on image data |
| `Pillow` | ≥ 10.0.0 | Image display inside tkinter |
| `tkinter` | built-in | Cross-platform desktop UI |
| `sqlite3` | built-in | Local attendance database |

---

## ⚙️ Installation

### Prerequisites

- Python **3.8+**
- A working **webcam**
- **CMake** (required to compile dlib)

### 1 · Install CMake

| OS | Command |
|---|---|
| Windows | `pip install cmake` |
| Linux | `sudo apt install cmake libopenblas-dev liblapack-dev` |
| macOS | `brew install cmake` |

### 2 · Install Python Dependencies

```bash
pip install -r requirements.txt
```

Or manually:

```bash
pip install opencv-python face_recognition numpy Pillow
```

> ⚠️ On Windows, install `cmake` → `dlib` → `face_recognition` **in that order**.

### 3 · Run

```bash
python attendance_system.py
```

The app creates `attendance.db`, `known_faces/`, and `captures/` automatically on first launch.

---

## 🚀 Usage

### First-Time Setup

1. Launch `attendance_system.py`
2. Go to **➕ Add Person** and register at least one person
3. Go to **📷 Live Camera** → press **▶ Start Camera**
4. Check **📊 Reports** anytime or export to CSV

### Adding a Person

**Method A — Upload image**
1. Click **📁 Upload Image**
2. Select a clear, front-facing photo
3. Enter name & department → **💾 Save Person**

**Method B — Live snapshot**
1. Click **📷 Capture from Camera**
2. Look at the webcam — face detection shown in preview
3. Click **📸 Take Snapshot**
4. Enter name & department → **💾 Save Person**

### Adjusting Tolerance

| Value | Behavior |
|---|---|
| `0.30` | Strict — fewer false positives, may miss angled faces |
| `0.50` | **Default** — balanced for well-lit environments |
| `0.70` | Permissive — catches more faces, risk of misidentification |

---

## 📁 File Structure

```
attendance_system.py      ← Main application (run this)
attendance.db             ← SQLite database (auto-created)
requirements.txt          ← Python dependencies
│
├── known_faces/          ← Registered face images (auto-managed)
│   ├── Alice.jpg
│   └── Bob.jpg
│
└── captures/             ← Auto-saved snapshots on detection
    ├── Alice_20260509_091234.jpg
    └── Bob_20260509_091401.jpg
```

---

## 🗄️ Database Schema

### `persons`

```sql
CREATE TABLE persons (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT UNIQUE NOT NULL,
    dept    TEXT DEFAULT '',
    added   TEXT NOT NULL          -- ISO 8601 datetime
);
```

### `logs`

```sql
CREATE TABLE logs (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    event   TEXT DEFAULT 'CHECK_IN',
    time    TEXT NOT NULL,          -- ISO 8601 datetime
    date    TEXT NOT NULL           -- YYYY-MM-DD
);
```

---

## 🔧 Configuration

Open `attendance_system.py` and edit the constants at the top:

```python
DB_PATH   = "attendance.db"   # Database file path
KNOWN_DIR = "known_faces"     # Face images directory
CAPTURE_DIR = "captures"      # Snapshot output directory
TOLERANCE = 0.50              # Default face match tolerance
FRAME_SKIP = 2                # Process every Nth frame (raise for speed)
```

---

## 🩺 Troubleshooting

| Problem | Fix |
|---|---|
| **Camera won't open** | Close other apps using the webcam. Try `VideoCapture(1)` instead of `VideoCapture(0)` |
| **Face not detected on upload** | Use a well-lit, clear, front-facing photo. Avoid sunglasses |
| **dlib install fails** | Install CMake first, then `dlib`, then `face_recognition` — in that order |
| **Recognition is slow** | Increase `FRAME_SKIP` to `4` or `6` at the top of the file |
| **Wrong name detected** | Lower the tolerance slider or re-register with a better photo |
| **Person logged multiple times** | By design, each person is logged once per calendar day |

---

## 📄 License

MIT License — free to use, modify, and distribute for personal and commercial purposes.

---

<div align="center">

Built with ❤️ using Python · OpenCV · face_recognition · tkinter · SQLite

</div>