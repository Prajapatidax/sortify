# Sortify — System Design & Architecture Document

Sortify is a production-ready, thread-safe desktop application built with Python 3.12+ and PySide6 (Qt6). This document details the software architecture, design principles, concurrency model, data persistence schema, and security guarantees.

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
                    │ Organizer, Duplicates, Search, Watchdog │
                    └────────────────────┬────────────────────┘
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   ▼                                           ▼
┌──────────────────────────────────────┐     ┌───────────────────────────────────┐
│           Data Storage Layer         │     │         Plugin Layer (AI)         │
│ SQLite DB (History, Stats, Watchdog) │     │  BasePlugin Engine (Extensible)   │
└──────────────────────────────────────┘     └───────────────────────────────────┘
```

---

## 🧩 Core Components & Modules

### 1. Presentation Layer (`ui/`)
- **[main_window.py](file:///d:/DAX/Sortify/ui/main_window.py):** Main window shell container holding the navigation sidebar, header toolbar, stacked page view (`QStackedWidget`), and status bar.
- **[sidebar.py](file:///d:/DAX/Sortify/ui/sidebar.py):** Windows 11 Fluent navigation sidebar with active page indicators and hover transitions.
- **[toolbar.py](file:///d:/DAX/Sortify/ui/toolbar.py):** Top header containing dynamic page title and 1-click theme switcher.
- **[theme.py](file:///d:/DAX/Sortify/ui/theme.py):** Fluent HSL QSS stylesheet generator managing Dark & Light themes.
- **[dashboard.py](file:///d:/DAX/Sortify/ui/dashboard.py):** Live metrics overview dashboard featuring system drive storage calculation (`shutil.disk_usage`) and real-time activity feeds.
- **[pages.py](file:///d:/DAX/Sortify/ui/pages.py):** Sub-pages container holding views for File Organizer, Instant Search Engine, Duplicate Finder, Operation History & Undo, Statistics, Settings, and About.

### 2. Business Logic Layer (`core/`)
- **[organizer.py](file:///d:/DAX/Sortify/core/organizer.py):** Core file organization engine. Performs recursive folder scanning, extension matching, safe collision resolution (`filename (1).ext`), file movement/copying, and 1-click operation undo.
- **[duplicates.py](file:///d:/DAX/Sortify/core/duplicates.py):** Two-stage cryptographic duplicate finder. Groups files by size first, then calculates chunked SHA-256 hashes only for matching sizes. Integrates with `send2trash` for safe Recycle Bin deletion.
- **[search.py](file:///d:/DAX/Sortify/core/search.py):** Rapid search engine supporting string matching, extension filtering, category filtering, and fuzzy ratio matching (`RapidFuzz`).
- **[watchdog_engine.py](file:///d:/DAX/Sortify/core/watchdog_engine.py):** Multi-threaded background folder observer using `watchdog` to automatically sort newly created incoming files.
- **[plugins.py](file:///d:/DAX/Sortify/core/plugins.py):** Plugin manager registry for integrating future AI modules (OCR, Image Classification, Semantic Search).

### 3. Data Storage & Configuration Layer
- **[database.py](file:///d:/DAX/Sortify/core/database.py):** Thread-safe SQLite singleton interface using `threading.RLock()`. Manages execution history, daily aggregate stats, search queries, and watched folders.
- **[settings.py](file:///d:/DAX/Sortify/core/settings.py):** Thread-safe JSON configuration manager (`settings.json`) persisting user preferences.
- **[config.py](file:///d:/DAX/Sortify/config.py):** Global file category mappings (`FILE_CATEGORIES`, `EXTENSION_MAP`), color palettes, and default constants.

---

## ⚡ Concurrency & Multi-Threading Model

GUI responsiveness is critical. Sortify offloads all disk I/O, hash computations, and recursive file scans from the Qt Main Event Loop using `QThread` workers:

| Worker Thread | Responsible For | Emitted Signals |
| :--- | :--- | :--- |
| `ScanWorker` | Folder tree scanning & file category determination | `finished_signal(list[FileInfo])` |
| `OrganizeWorker` | Batch move/copy operations, collision resolution & DB logging | `finished_signal(ops, count, total_bytes)` |
| `DuplicateWorker` | Size pre-filtering & SHA-256 hash calculations | `progress_signal(pct, name)`, `finished_signal(groups)` |
| `SearchWorker` | Directory matching & fuzzy ratio processing | `finished_signal(results)` |

---

## 🗄 Database Schema (`database.db`)

Sortify utilizes an embedded SQLite database managed via thread-safe re-entrant locks (`RLock`):

### 1. `history` Table
Stores execution logs for single-click operation undo:
```sql
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    source_path TEXT NOT NULL,
    dest_path TEXT NOT NULL,
    operation_type TEXT NOT NULL,  -- 'move' or 'copy'
    category TEXT NOT NULL,
    subcategory TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    is_undone INTEGER DEFAULT 0
);
```

### 2. `statistics` Table
Tracks daily aggregate processed files and byte storage metrics:
```sql
CREATE TABLE IF NOT EXISTS statistics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT UNIQUE NOT NULL,
    total_organized INTEGER DEFAULT 0,
    total_bytes INTEGER DEFAULT 0,
    category_counts_json TEXT DEFAULT '{}'
);
```

### 3. `search_history` Table
Records search query history for quick retrieval.

### 4. `watched_folders` Table
Persists active watchdog monitoring paths across app restarts.

---

## 🔒 Security & Path Safety

1. **Path Traversal Protection ([core/utils.py](file:///d:/DAX/Sortify/core/utils.py#L73)):** `validate_path_safety` verifies that all target paths remain strictly inside intended base directories to prevent directory traversal vulnerabilities.
2. **Hidden System File Protection ([core/utils.py](file:///d:/DAX/Sortify/core/utils.py#L87)):** System attributes and dotfiles (`.DS_Store`, `thumbs.db`, `desktop.ini`) are excluded by default to avoid corrupting OS metadata.
3. **Collision Safety:** Duplicate target filenames automatically append increments (`photo (1).png`, `photo (2).png`) when `safe_overwrite` is enabled.
4. **Non-Destructive Deletion:** Duplicate cleanup routes files to the Windows Recycle Bin via `send2trash` rather than permanently deleting bytes from disk.
