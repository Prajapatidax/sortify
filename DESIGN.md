# Sortify v2.0.5 — System Design & Architecture Document

Sortify is a production-ready, thread-safe desktop application built with Python 3.12+ and PySide6 (Qt6). This document details the software architecture, design principles, access checker engine, modular integrity validators, concurrency model, data persistence schema, and security guarantees.

---

## 🏗 Architecture Overview

Sortify adopts a strict **Layered Architecture (N-Tier)** decoupling presentation from business logic and data storage.

```
                    ┌─────────────────────────────────────────┐
                    │            Presentation Layer           │
                    │   PySide6 UI (Widgets, QSS, Animations)  │
                    └────────────────────┬────────────────────┘
                                         │  Signals & Slots
                                         ▼
                    ┌─────────────────────────────────────────┐
                    │           Concurrency Layer             │
                    │   QThread Workers (Non-Blocking Tasks)  │
                    └────────────────────┬────────────────────┘
                                         │  Direct Calls
                                         ▼
                    ┌─────────────────────────────────────────┐
                    │            Business Logic Layer         │
                    │ Organizer, Access Engine, Integrity     │
                    └────────────────────┬────────────────────┘
                                         │
       ┌───────────────────┼─────────────────────┼────────────────────┐
       ▼                   ▼                     ▼                    ▼
┌───────────────┐ ┌───────────────────┐ ┌──────────────────┐ ┌─────────────────┐
│ SQLite DB     │ │ ACCESS CHECKER    │ │ FORMAT REGISTRY  │ │ Plugin Layer    │
│ (access_scans)│ │ (core/access/)    │ │ & Type Detector  │ │ (BasePlugin AI) │
└───────────────┘ └───────────────────┘ └──────────────────┘ └─────────────────┘
```

---

## 🧩 Core Components & Modules (v2.0.5)

### 1. Presentation Layer (`ui/`)
- **[main_window.py](file:///d:/DAX/Sortify/ui/main_window.py):** Main window shell container holding sidebar navigation, header toolbar, stacked page view (`QStackedWidget`), and status bar.
- **[sidebar.py](file:///d:/DAX/Sortify/ui/sidebar.py):** Windows 11 Fluent navigation sidebar.
- **[access_page.py](file:///d:/DAX/Sortify/ui/access_page.py):** File Read & Write Access Checker view featuring Drag & Drop, non-blocking `AccessWorker` (`QThread`), interactive summary metric cards, status filter pills, results table, inspector details panel, and report exporters (`CSV`, `JSON`, `TXT`).
- **[integrity_page.py](file:///d:/DAX/Sortify/ui/integrity_page.py):** Advanced Integrity Checker view.

### 2. Core Business Engine (`core/`)
- **[database.py](file:///d:/DAX/Sortify/core/database.py):** Thread-safe SQLite database interface with connection pool locking.
- **[organizer.py](file:///d:/DAX/Sortify/core/organizer.py):** File organization scanner, move/copy engine, and 1-click undo.
- **[duplicates.py](file:///d:/DAX/Sortify/core/duplicates.py):** 2-pass size pre-filtering and 64KB chunked SHA-256 duplicate finder.
- **[search.py](file:///d:/DAX/Sortify/core/search.py):** Instant search & RapidFuzz fuzzy search engine.
- **[access/](file:///d:/DAX/Sortify/core/access/):** Non-destructive read/write access inspector engine.
- **[integrity/](file:///d:/DAX/Sortify/core/integrity/):** 70+ format structural integrity validator engine.

---

## 🔒 Security & Non-Destructive Guarantees

1. **Target User File Preservation:** Writeability checks **NEVER** modify, append to, truncate, or rename target user files. SHA-256 content digests remain 100% identical before and after checks.
2. **Directory Creation Probes:** Directory writeability is verified using temporary collision-resistant test files (`.sortify_access_test_<uuid>.tmp`) flushed and unlinked immediately.
3. **Symlink Protection:** Symlink traversal is disabled by default (`follow_symlinks=False`). Broken symlinks return `INACCESSIBLE`.
4. **Protected System Directory Exclusion:** Recursion automatically skips OS system directories (`C:\Windows`, `C:\Program Files`, `$Recycle.Bin`, `.git`, `.venv`).
