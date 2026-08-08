# Sortify — AI-Powered Smart File Organizer

Sortify is a production-ready, thread-safe desktop application built with **Python 3.12+** and **PySide6 (Qt6)**. It automatically organizes files into dynamic, categorized directory trees based on file type, extension, metadata, and optional AI classification.

---

## 📚 Documentation Index

For in-depth documentation on architecture, design tokens, operational mechanics, and contributing guidelines, explore the dedicated documentation guides:

- 📖 **[HOW_IT_WORKS.md](file:///d:/DAX/Sortify/HOW_IT_WORKS.md):** Detailed User Guide & Operational Manual covering File Scanning, Categorization rules, SHA-256 Duplicate Hashing, Instant Search, 1-Click Undo, Real-time Watchdog, and Settings.
- 🏗 **[DESIGN.md](file:///d:/DAX/Sortify/DESIGN.md):** System Architecture, Layered N-Tier Design, Multi-Threading Concurrency (`QThread`), SQLite Schema, and Path Traversal Security Guarantees.
- 🎨 **[LAYOUT.md](file:///d:/DAX/Sortify/LAYOUT.md):** UI Layout Hierarchy, Windows 11 Fluent HSL Aesthetic Tokens, QSS Stylesheets, Dark & Light Mode Theme Engine, and Visual Design Principles.
- 🤝 **[CONTRIBUTING.md](file:///d:/DAX/Sortify/CONTRIBUTING.md):** Developer Guide on extending custom file categories, building AI plugins (`BasePlugin`), and running automated unit tests.

---

## 🌟 Key Features

* **Multi-File & Folder Organization:** Sort files automatically into category subdirectories (`Programming/Python`, `Images/PNG`, `Documents/PDF`, etc.) in **Move** or **Copy** mode.
* **Modern Windows 11 Fluent UI:** Dark & Light themes (`Zinc 900` / `Slate 50`), responsive layout grids, smooth hover animations, and HSL custom QSS aesthetics.
* **Instant Search Engine:** Rapid local file search supporting string queries, category filtering, and fuzzy string matching (`RapidFuzz`).
* **SHA-256 Duplicate Finder:** Two-pass duplicate scanner filtering files by size first, then calculating 64KB chunked SHA-256 cryptographic hashes.
* **Recycle Bin Cleanup:** Delete selected duplicate copies safely using `send2trash`.
* **Operation History & 1-Click Undo:** Track all moved files in an embedded SQLite database with single-click restore capabilities.
* **Real-time Folder Watchdog:** Background directory monitoring service that automatically categorizes incoming files.
* **Extensible AI Plugin Architecture:** Modular plugin system ready for OCR, AI Image Classification, Tagging, and LLM naming modules.
* **100% Offline & Private:** Zero cloud dependencies; all databases, searches, and operations run locally on your device.

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.12+

### 1. Installation

```bash
# Install dependencies
pip install -r requirements.txt
```

### 2. Launch Application

```bash
python app.py
```

---

## 📁 Directory Architecture

```
sortify/
├── .gitignore                  # Git exclusion rules for bytecode, DBs, and logs
├── README.md                   # Main documentation landing page
├── HOW_IT_WORKS.md             # Comprehensive User Manual & Operational Guide
├── DESIGN.md                   # System Architecture & Technical Design Document
├── LAYOUT.md                   # UI Layout Hierarchy & HSL QSS Styling System
├── CONTRIBUTING.md             # Developer setup, category extension & plugin guide
├── app.py                      # Main Application Entry Point
├── config.py                   # Global constants, extensions & category mappings
├── requirements.txt            # Python dependencies (PySide6, Watchdog, Send2Trash, RapidFuzz)
├── database.db                 # Embedded SQLite database (history, stats, watched folders)
├── settings.json               # Persistent application settings
├── logs/                       # Application logs directory
│   └── application.log
├── history/                    # Operation undo snapshots
├── assets/                     # Icons, themes, images
├── core/                       # Business Logic Layer
│   ├── models.py               # Data Models & Data Classes
│   ├── database.py             # SQLite helper & schema management (threading.RLock)
│   ├── settings.py             # Thread-safe JSON settings engine
│   ├── utils.py                # Logger, path safety, and byte formatters
│   ├── organizer.py            # Scanner, organizer & undo engine
│   ├── duplicates.py           # SHA256 duplicate hashing & send2trash engine
│   ├── search.py               # Instant search & RapidFuzz engine
│   ├── watchdog_engine.py      # Background folder observer
│   └── plugins.py              # Extensible AI plugin manager
└── ui/                         # Presentation Layer (PySide6 GUI)
    ├── main_window.py          # Main Window Shell Container
    ├── sidebar.py              # Windows 11 Navigation Sidebar
    ├── toolbar.py              # Header Toolbar with theme switcher
    ├── theme.py                # Fluent Dark & Light PySide6 QSS engine
    ├── dashboard.py            # Overview Dashboard view (Live storage & stats)
    └── pages.py                # Sub-page views (Organize, Search, Duplicates, History, Stats, Settings, About)
```
