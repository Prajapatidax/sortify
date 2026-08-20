# Sortify v2.0.5 — AI-Powered Smart File Organizer & Access Checker

Sortify is a production-ready, thread-safe desktop application built with **Python 3.12+** and **PySide6 (Qt6)**. It automatically organizes files into dynamic, categorized directory trees, verifies structural integrity, inspects read/write file access permissions non-destructively, and detects duplicates.

---

## 📚 Documentation Index

For in-depth documentation on architecture, design tokens, operational mechanics, and contributing guidelines, explore the dedicated documentation guides:

- 📖 **[HOW_IT_WORKS.md](HOW_IT_WORKS.md):** Detailed User Guide & Operational Manual covering File Scanning, Categorization, Integrity Checking, File Access & Permission Checking, SHA-256 Hashing, Instant Search, 1-Click Undo, Watchdog, and Settings.
- 🏗 **[DESIGN.md](DESIGN.md):** System Architecture, Access Checker Engine (`core/access/`), Centralized Format Registry, Concurrency (`QThread`), SQLite Schema, and Security Guarantees.
- 🎨 **[LAYOUT.md](LAYOUT.md):** UI Layout Hierarchy, Windows 11 Fluent HSL Aesthetic Tokens, QSS Stylesheets, Access Checker Page specs, Dark & Light Mode Theme Engine.
- 🤝 **[CONTRIBUTING.md](CONTRIBUTING.md):** Developer Guide on extending custom file categories, building format-specific integrity validators, writing custom access inspectors, creating AI plugins (`BasePlugin`), and running unit tests.

---

## 🌟 Key Features (v2.0.5)

* **Multi-File & Folder Organization:** Sort files automatically into category subdirectories (`Programming/Python`, `Images/PNG`, `Documents/PDF`, etc.) in **Move** or **Copy** mode.
* **🔑 File Read & Write Access Checker:** Check single files, multiple selected files, or entire folder trees recursively to determine file readability, writeability, and directory creation access (`READ_WRITE`, `READ_ONLY`, `WRITABLE`, `READABLE`, `INACCESSIBLE`, `UNKNOWN`).
* **🔒 100% Non-Destructive Write Inspection:** Target user files are **NEVER** modified, appended to, truncated, or renamed! Proves writeability via safe update handle tests (`r+b`) or collision-resistant temporary directory probes (`.sortify_access_test_<uuid>.tmp`). SHA-256 content hashes remain 100% identical before and after access checks.
* **🛡️ Advanced Universal Integrity Checker:** Zero-false-unsupported integrity engine. Eliminates false `UNSUPPORTED` outcomes for `.zip`, `.tsx`, `.wasm`, `.svg`, `.db`, `.pkl`, `.exe`, `.iso`, `.bin`, `.log`, `.ldb`, `.scss`, and 70+ developer/media file formats.
* **Modern Windows 11 Fluent UI:** Dark & Light themes (`Zinc 900` / `Slate 50`), responsive layout grids, smooth hover animations, status color badges, interactive summary stat cards, and HSL custom QSS aesthetics.
* **Instant Search Engine:** Rapid local file search supporting string queries, category filtering, and fuzzy string matching (`RapidFuzz`).
* **SHA-256 Duplicate Finder:** Two-pass duplicate scanner filtering files by size first, then calculating 64KB chunked SHA-256 cryptographic hashes.
* **Recycle Bin Cleanup:** Delete selected duplicate copies safely using `send2trash`.
* **Operation History & 1-Click Undo:** Track all moved files in an embedded SQLite database with single-click restore capabilities.
* **Real-time Folder Watchdog:** Background directory monitoring service that automatically categorizes incoming files.
* **Extensible AI Plugin Architecture:** Modular plugin system ready for OCR, AI Image Classification, Tagging, and LLM naming modules.
* **100% Offline & Private:** Zero cloud dependencies; all databases, integrity scans, access checks, searches, and operations run locally on your device.

---

## 🔒 100% Local & Offline

Your files are never uploaded to a remote server. The application performs:

* File scanning locally
* Integrity verification locally
* Read & Write Access checking locally
* File searching locally
* Duplicate detection locally
* File organization locally
* SQLite operations locally
* Watchdog monitoring locally

---

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.12+

### 1. Installation

Clone the repository:
```bash
git clone https://github.com/Prajapatidax/sortify.git
cd sortify
```

Create virtual environment:
```bash
python -m venv venv
```

Activate it:
```bash
venv\Scripts\activate      # Windows
source venv/bin/activate    # Linux / macOS
```

Install dependencies:
```bash
pip install -r requirements.txt
```

### 2. Launch Application

```bash
python app.py
```

---

## 🧪 Testing

Run the full test suite:

```bash
# Run organizer test suite
python tests/test_organizer.py

# Run search engine test suite
python tests/test_search.py

# Run duplicate finder test suite
python tests/test_duplicates.py

# Run access checker test suite
python tests/test_access_checker.py

# Run database manager test suite
python tests/test_database.py

# Run settings manager test suite
python tests/test_settings.py

# Run core utilities test suite
python tests/test_utils.py

# Run format expansion & integrity test suites
python tests/test_format_expansion.py
python tests/test_integrity_advanced.py
python tests/test_integrity.py
```

---

## 📁 Directory Architecture

```
sortify/
├── README.md                   # Main documentation landing page (v2.0.5)
├── HOW_IT_WORKS.md             # Comprehensive User Manual & Operational Guide
├── DESIGN.md                   # System Architecture & Technical Design Document
├── LAYOUT.md                   # UI Layout Hierarchy & HSL QSS Styling System
├── CONTRIBUTING.md             # Developer setup, integrity & access checker guide
├── app.py                      # Main Application Entry Point (v2.0.5)
├── config.py                   # Global constants, extensions & category mappings
├── requirements.txt            # Python dependencies
├── database.db                 # Embedded SQLite database (history, stats, integrity & access scans)
├── settings.json               # Persistent application settings
├── core/                       # Business Logic Layer
│   ├── models.py               # Data Models & Data Classes
│   ├── database.py             # SQLite helper & schema management
│   ├── settings.py             # Thread-safe JSON settings engine
│   ├── utils.py                # Logger, path safety, and byte formatters
│   ├── organizer.py            # Scanner, organizer & undo engine
│   ├── duplicates.py           # SHA256 duplicate hashing & send2trash engine
│   ├── search.py               # Instant search & RapidFuzz engine
│   ├── watchdog_engine.py      # Background folder observer
│   ├── plugins.py              # Extensible AI plugin manager
│   ├── access/                 # File Read & Write Access Engine
│   └── integrity/              # Advanced File & Folder Integrity Engine
├── ui/                         # Presentation Layer (PySide6 GUI)
│   ├── main_window.py          # Main Window Shell Container
│   ├── sidebar.py              # Navigation Sidebar
│   ├── toolbar.py              # Header Toolbar with theme switcher
│   ├── theme.py                # Fluent Dark & Light PySide6 QSS engine
│   ├── dashboard.py            # Overview Dashboard view
│   ├── integrity_page.py       # Advanced File & Folder Integrity Checker View
│   ├── access_page.py          # File Read & Write Access Checker View
│   └── pages.py                # Sub-page views (Organize, Search, Duplicates, History, Stats, Settings, About)
└── tests/                      # Test Suite (100% PASS)
    ├── test_organizer.py           # File organization & undo tests
    ├── test_search.py              # Instant & fuzzy search tests
    ├── test_duplicates.py          # Cryptographic duplicate finder tests
    ├── test_access_checker.py      # Non-destructive access checker tests
    ├── test_database.py            # SQLite database schema & history tests
    ├── test_settings.py            # Settings persistence & fallback tests
    ├── test_utils.py               # Utility, security & path safety tests
    ├── test_integrity.py           # Baseline integrity tests
    ├── test_integrity_advanced.py  # Advanced integrity tests
    └── test_format_expansion.py    # Format Expansion tests
```

---

## 📄 License

This project is open source. See the repository license for details.

---

## 👨‍💻 Developer

### Dax Prajapati

Computer Engineering Student & Developer

🌐 **Website:** [https://prajapatidax.co.in](https://prajapatidax.co.in)  
💼 **LinkedIn:** [https://www.linkedin.com/in/dax-prajapati1707](https://www.linkedin.com/in/dax-prajapati1707)  
🐙 **GitHub:** [https://github.com/Prajapatidax](https://github.com/Prajapatidax)  
📦 **Sortify Repository:** [https://github.com/Prajapatidax/sortify](https://github.com/Prajapatidax/sortify)  

---

> **Sortify v2.0.5** — *Stability & Bug Fix Release.* 🛡️🔑🗂️
