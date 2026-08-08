# Sortify — UI Layout & Visual Design System

Sortify features a modern Windows 11 Fluent interface built entirely with Vanilla PySide6 (Qt6) and custom HSL QSS stylesheets. It provides dynamic dark and light themes, smooth layout transitions, responsive resizing, and clean visual typography.

---

## 🎨 Design Philosophy & Aesthetics

1. **Windows 11 Fluent Geometry:** Rounded corners (`border-radius: 8px`), generous padding, soft borders, and elevated cards.
2. **HSL Tailored Color Palette:** Carefully selected Zinc and Slate color tokens avoiding generic plain red/blue/green colors.
3. **High Contrast Typography:** Clean hierarchy using system font stacks (`Segoe UI`, `SF Pro Display`, `Inter`) with distinct font sizes and weights.
4. **Visual Feedback & Micro-Interactions:** Subtle hover states (`:hover`), active click states (`:pressed`), pointer hand cursors (`Qt.PointingHandCursor`), and progress bar chunk gradients.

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
│  [⚡ Organize]  │   │     (Dashboard / Organize / Search / Duplicates / etc.)      │   │
│  [🔍 Search]    │   │                                                              │   │
│  [✨ Dups]      │   └──────────────────────────────────────────────────────────────┘   │
│  [↩️ History]   │                                                                      │
│  [📊 Stats]     │                                                                      │
│  [⚙️ Settings]  │                                                                      │
│  [ℹ️ About]     │                                                                      │
│                 ├──────────────────────────────────────────────────────────────────────┤
│                 │                            STATUS BAR                                │
│                 │  View: File Organizer                                   Ready        │
└─────────────────┴──────────────────────────────────────────────────────────────────────┘
```

---

## 🎨 Theme Engine & Color Palette Tokens

The theme engine ([ui/theme.py](file:///d:/DAX/Sortify/ui/theme.py)) dynamically injects custom QSS stylesheets across all widgets upon theme toggle:

### Dark Theme Palette (`Zinc 900` Base)
```ini
Main Background       = #18181b (Zinc 900)
Sidebar Background    = #0f0f11 (Dark Zinc)
Card Background       = #27272a (Zinc 800)
Card Hover           = #3f3f46 (Zinc 700)
Input Field Background= #27272a (Zinc 800)
Text Main             = #f4f4f5 (Zinc 100)
Text Muted            = #a1a1aa (Zinc 400)
Primary Accent        = #6366f1 (Indigo 500)
Primary Accent Hover  = #4f46e5 (Indigo 600)
Borders               = #3f3f46 (Zinc 700)
Success Status        = #10b981 (Emerald 500)
```

### Light Theme Palette (`Slate 50` Base)
```ini
Main Background       = #f8fafc (Slate 50)
Sidebar Background    = #ffffff (Pure White)
Card Background       = #ffffff (White Card)
Card Hover           = #f1f5f9 (Slate 100)
Input Field Background= #f1f5f9 (Slate 100)
Text Main             = #0f172a (Slate 900)
Text Muted            = #64748b (Slate 500)
Primary Accent        = #4f46e5 (Indigo 600)
Primary Accent Hover  = #4338ca (Indigo 700)
Borders               = #e2e8f0 (Slate 200)
Success Status        = #059669 (Emerald 600)
```

---

## 📱 Page-by-Page View Layout

### 1. Overview Dashboard Page (`DashboardPage`)
- **Header Welcome Banner:** Gradient banner (`#4f46e5` ➔ `#7c3aed`) with title, subtitle, and "🚀 Start Organizing" call-to-action button.
- **2x3 Metric Card Grid:** 6 Statistical cards featuring custom icon pill backgrounds (`Total Organized`, `Images`, `Videos`, `Documents`, `Programming`, `Archives`).
- **Lower Split Container (2:1 Ratio):**
  - Left: Recent Activity list widget displaying real-time operation history.
  - Right: Storage Metrics card with system drive progress bar (`shutil.disk_usage`) and duplicate scan shortcut button.

### 2. File Organizer Page (`OrganizePage`)
- **Source & Target Selector Bar:** Dual path inputs with `📁 Browse` buttons and drag & drop dropzone.
- **Operation Mode Selector:** Move vs Copy mode dropdown.
- **File Preview Table (`QTableWidget`):** 5-Column interactive table showing `File Name`, `Extension`, `Category`, `Size`, and `Target Folder`.
- **Action Bar:** `🔍 Scan Files` and `⚡ Organize Now` primary action buttons.

### 3. Instant Search Engine Page (`SearchPage`)
- **Target Directory Input:** Configurable search root folder.
- **Search Bar:** Real-time query input box, Category filter dropdown (`Programming`, `Images`, `Documents`, etc.), and `🔍 Search` button.
- **Results Table:** Displays matched files. Double-clicking any row opens the file location instantly in Windows Explorer.

### 4. Duplicate File Finder Page (`DuplicatePage`)
- **Folder Selector & Hashing Bar:** `📁 Browse Target` and `✨ Start Hash Scan` buttons.
- **Duplicate Grouping Table:** 5-Column checkable table displaying grouped duplicate files (`[Original]` vs `[Copy]`) with SHA-256 signatures.
- **Cleanup Action:** `🗑️ Clean Selected Duplicates` button sending checked duplicates directly to the Windows Recycle Bin (`send2trash`).

### 5. Operation History & Undo Page (`HistoryPage`)
- **Log Table:** Full audit table displaying `ID`, `Timestamp`, `Operation`, `Source Path`, `Destination Path`, and `Status`.
- **Undo Action Bar:** `🔄 Refresh Log` and `↩️ Undo Last Operation` buttons.

### 6. Analytics & Storage Insights Page (`StatisticsPage`)
- **Overview Metric Card:** Total files processed and total byte storage formatted in human-readable units (KB, MB, GB).
- **Category Breakdown Progress Bars:** Visual progress bars displaying file category distributions.

### 7. Application Settings Page (`SettingsPage`)
- **Configuration Controls:** Theme selector (`Dark` / `Light`), real-time Watchdog toggle, Desktop notifications toggle, Safe duplicate overwrite toggle, and System file ignore toggle.
- **Save Button:** Writes configuration to `settings.json` and updates application theme live.
