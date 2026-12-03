# Sortify v3.0.0 — UI Layout & Visual Design System

Sortify features a modern Windows 11 Fluent interface built with PySide6 (Qt6) and custom HSL QSS stylesheets, paired with a responsive modern Web Application (`web/public/`). It provides dynamic dark and light themes, smooth layout transitions, responsive resizing, and clean typography.

---

## 📐 Desktop Layout Architecture & Hierarchy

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
│  [📊 Dashboard] │   │                         ACTIVE PAGE                          │   │
│  [📂 Organize]  │   │  (Dashboard / Organize / Search / Integrity / Access / Cloud)│   │
│  [🔍 Search]    │   │                                                              │   │
│  [🛡️ Integrity] │   └──────────────────────────────────────────────────────────────┘   │
│  [🔒 Access]    │                                                                      │
│  [☁️ Cloud]     │                                                                      │
│  [👯 Dups]      │                                                                      │
│  [📜 History]   │                                                                      │
│  [📈 Stats]     │                                                                      │
│  [⚙️ Settings]  │                                                                      │
│  [ℹ️ About]     │                                                                      │
│                 ├──────────────────────────────────────────────────────────────────────┤
│                 │                            STATUS BAR                                │
│                 │  View: Cloud Storage (v3.0.0)                            Ready       │
└─────────────────┴──────────────────────────────────────────────────────────────────────┘
```

---

## 📱 Desktop Cloud Storage Launcher (`CloudPage` - Index 5)

1. **Header Row:**
   - Title: `☁️ Temporary Cloud Storage`
   - Server Status Badge: `🟢 Cloud Server: Active (http://127.0.0.1:5000)`, `🟡 Starting...`, or `⚪ Standby`.
2. **Hero Launch Banner:**
   - Indigo/Violet gradient background (`#4f46e5` ➔ `#7c3aed`).
   - Title: `Sortify Cloud — Temporary Storage Web Portal`
   - Subtitle: Explains 30-day temporary retention, Razorpay payments, and ZIP folder preservation.
   - Button: `[ 🚀 Open Sortify Cloud in Browser ]` — Lazily spawns `web/server.py` in background and automatically opens default browser.
3. **2x2 Feature Showcase Grid:**
   - `📦 Folder → ZIP Preservation`
   - `⏳ 30-Day Temporary Retention`
   - `💳 Razorpay Secure Checkout`
   - `🔒 100% Private Cloud Storage`
4. **Portal URL Bar:**
   - Read-only URL box with `[ 📋 Copy Link ]` and `[ 🔗 Launch ]` buttons.
5. **Local Separation Guarantee Footer:**
   - Emphasizes that all local desktop operations run 100% free and offline without login.

---

## 🌐 Sortify Cloud Web Application Layout (`web/public/`)

1. **Navbar:**
   - Brand logo and title `✨ Sortify Cloud`.
   - Dark/Light mode theme toggle (`🌙` / `☀️`).
   - User profile badge & Sign Out / Sign In button.
2. **Hero Section (Unauthenticated):**
   - Title: `Temporary Cloud Storage: Safe, Fast & Auto-Expiring`.
   - Auth Card with tabs: `[ 🔑 Sign In ]`, `[ ✨ Create Account ]`, `[ 🔄 Forgot ]`.
   - Supabase Auth automated email verification.
3. **Dashboard (Authenticated):**
   - **Verification Alert Banner:** Shown when email is unverified with Resend and Check actions.
   - **4 Metric Cards:** `💾 Storage Used`, `📁 Active Files`, `⏰ Expiring Soon (<24h)`, `⏳ Max 30d Lifetime`.
   - **Upload Control Section:**
     - Mode switcher: `[ 📄 Single / Multiple Files ]` vs `[ 📁 Folder (as ZIP) ]`.
     - Drag & Drop Dropzone.
     - Storage Duration Slider (1 to 30 Days) with live price calculation (Day 1 Base ₹100 + 10%/day).
     - Action button: `[ 💳 Pay with Razorpay & Upload ]`.
     - Live progress bar showing packing and uploading progress.
   - **Cloud Files Table:**
     - Search input, Status filter dropdown (`All`, `Active`, `Expiring Soon`, `Expired`), and Refresh button.
     - Columns: `Name`, `Size`, `Type`, `Uploaded`, `Expires (UTC)`, `Status`, `Actions`.
     - Row actions: `⬇️ Download`, `📂 Extract` (for ZIPs), `⏳ Extend`, `🗑️ Delete`.
4. **Storage Extension Modal:**
   - Allows extending active file storage up to 30 days maximum via Razorpay checkout.
