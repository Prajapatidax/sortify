# Sortify v2.0.5 — UI Layout & Visual Design System

Sortify features a modern Windows 11 Fluent interface built entirely with Vanilla PySide6 (Qt6) and custom HSL QSS stylesheets. It provides dynamic dark and light themes, smooth layout transitions, responsive resizing, and clean visual typography.

---

## 📐 Layout Architecture & Hierarchy

The application layout follows a nested two-column split container:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                    MAIN WINDOW                                         │
├─────────────────┬──────────────────────────────────────────────────────────────────────┤
│                 │                           HEADER TOOLBAR                             │
│                 │  [Title Label]                              [☀️/🌙 Theme Switcher]   │
│                 ├──────────────────────────────────────────────────────────────────────┤
│                 │                                                                      │
│                 │                            STACKED PAGES                             │
│                 │                          (QStackedWidget)                            │
│     SIDEBAR     │                                                                      │
│   NAVIGATION    │   ┌──────────────────────────────────────────────────────────────┐   │
│                 │   │                                                              │   │
│  [📁 Dashboard] │   │                         ACTIVE PAGE                          │   │
│  [⚡ Organize]  │   │   (Dashboard / Organize / Search / Integrity / Access / etc) │   │
│  [🔍 Search]    │   │                                                              │   │
│  [🛡️ Integrity] │   └──────────────────────────────────────────────────────────────┘   │
│  [🔒 Access]    │                                                                      │
│  [✨ Dups]      │                                                                      │
│  [↩️ History]   │                                                                      │
│  [📊 Stats]     │                                                                      │
│  [⚙️ Settings]  │                                                                      │
│  [ℹ️ About]     │                                                                      │
│                 ├──────────────────────────────────────────────────────────────────────┤
│                 │                            STATUS BAR                                │
│                 │  View: Access Check (v2.0.5)                             Ready       │
└─────────────────┴──────────────────────────────────────────────────────────────────────┘
```

---

## 📱 Page-by-Page View Layout

### 1. Overview Dashboard Page (`DashboardPage`)
- **Header Welcome Banner:** Gradient banner (`#4f46e5` ➔ `#7c3aed`) with title, subtitle, and "🚀 Start Organizing" button.
- **2x3 Metric Card Grid:** 6 Statistical cards displaying category metrics.

### 2. File Access & Permissions Page (`AccessPage`)
- **Action Control Bar:** `📄 Select Files`, `📁 Select Folder`, `☐ Follow symbolic links`, `🔍 Start Scan`, and `⏹ Cancel` with Drag & Drop dropzone.
- **Summary Metric Cards Bar:** 4 Stat cards displaying `✏️ Read / Write`, `🔒 Read Only`, `⚠️ Inaccessible`, and `📁 Dir Writable`.
- **Status Filter Pills Bar:** Filter buttons (`All`, `✏️ Read/Write`, `🔒 Read Only`, `📖 Readable`, `🖊 Writable`, `⚠️ Inaccessible`, `❓ Unknown`).
- **Results Table (`QTableWidget`):** 6-Column table displaying `File`, `Read`, `Write`, `Dir Create`, `Status`, and `Reason` with status color badges.
- **Inspector Panel:** Right details card displaying File Name, Path, Size, Readability, Writeability, Directory Writeability, Status, Reason, and Checked At.
- **Report Exporters:** `📥 Export CSV`, `📥 Export JSON`, `📥 Export TXT`.

### 3. Advanced File Integrity Page (`IntegrityPage`)
- Advanced structural integrity checker view.

### 4. File Organizer Page (`OrganizePage`)
- Source/target directory selection and Move/Copy organization.

### 5. Instant Search Engine Page (`SearchPage`)
- Real-time file search and fuzzy string matching.

### 6. Duplicate File Finder Page (`DuplicatePage`)
- 2-Pass SHA-256 duplicate scanner and Recycle Bin cleanup.
