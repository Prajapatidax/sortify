# Sortify v3.0.0 — AI-Powered Smart File Organizer & Web Temporary Cloud Storage

Sortify is a production-ready desktop and web hybrid application built with **Python 3.12+**, **PySide6 (Qt6)**, and a dedicated **Web Cloud Application**. It organizes files locally into dynamic categorized directory trees, verifies structural integrity, inspects read/write file access permissions non-destructively, detects duplicates, and provides **temporary cloud storage powered by Supabase Auth, PostgreSQL, private Storage, and Razorpay Payments**.

---

## 🏛️ Hybrid Architecture Overview

```text
                         SORTIFY
                            │
             ┌──────────────┴──────────────┐
             │                             │
             ▼                             ▼
      SORTIFY DESKTOP                SORTIFY CLOUD
        Windows App                    Web App
             │                             │
             │                       ┌─────┴─────┐
             │                       │           │
             │                    Supabase    Razorpay
             │                       │
             │             ┌─────────┼─────────┐
             │             │         │         │
             │            Auth       DB      Storage
             │             │         │         │
             │          Native      RLS      Private
             │
             └────── Local Only (100% Free & Offline)
```

1. **Sortify Desktop Application (Local Only):**
   - 100% free, account-less, and offline-first desktop file organizer, instant search, duplicate detector, integrity checker, and access permissions inspector.
   - The desktop `Cloud Storage` tab serves as a clean **Cloud Hub launcher** with a single `[ 🚀 Open Sortify Cloud in Browser ]` button that opens the web portal in the user's default browser via `webbrowser.open()`.
   - Zero passwords or Razorpay secrets in desktop code.
2. **Sortify Cloud Web Application (`web/`):**
   - **Authentication:** Native Supabase Auth with automated email verification and password reset.
   - **Browser-Based Folder Packaging:** Client-side JSZip compresses folder directories into `.zip` archives directly in the browser, preserving complete nested directory hierarchy (`MyProject/src/...`) with zero server memory overhead.
   - **Razorpay Checkout:** Transparent server-authoritative pricing (Day 1 Base ₹100 + 10%/day up to 30 days max) verified server-side with HMAC-SHA256 signatures.
   - **Temporary Cloud Storage:** Stored in private Supabase Storage buckets with short-lived signed download links and automatic server-side 30-day expiration cleanup.

---

## 📚 Documentation Index

- 📖 **[HOW_IT_WORKS.md](HOW_IT_WORKS.md):** User Guide & Operational Manual covering Local Zero-Friction Organization, Web Portal Cloud Workflows, Supabase Auth Email Verification, Razorpay Checkout, Temporary Cloud Storage, 30-Day Retention, SHA-256 Hashing, Instant Search, 1-Click Undo, and Settings.
- 🏗 **[DESIGN.md](DESIGN.md):** System Architecture, Hybrid Local/Cloud Separation, Razorpay Server Signature Verification, Web REST APIs, JSZip Preservation, PostgreSQL Schema, and Security Guarantees.
- 🎨 **[LAYOUT.md](LAYOUT.md):** UI Layout Hierarchy, Windows 11 Fluent HSL Aesthetic Tokens, QSS Stylesheets, Web Application UI specs, Razorpay Checkout Modal, Dark & Light Mode Theme Engine.
- 🤝 **[CONTRIBUTING.md](CONTRIBUTING.md):** Developer Guide on extending custom file categories, building format-specific integrity validators, configuring Supabase and Razorpay sandbox credentials, and running unit tests.

---

## 🌟 Key Features (v3.0.0)

* **🛡️ Zero-Friction Local Mode (100% Free & Offline):** Opening the app, organizing files, searching, duplicate detection, integrity checking, access checking, history, undo, and watchdog monitoring **never require an account or internet connection**.
* **🌐 Web Cloud Portal (`web/`):** A responsive, standalone web application handling Supabase Auth, temporary file storage, folder ZIP packaging, and Razorpay checkout.
* **💳 Secure Razorpay Payments:** Commercial checkout for temporary storage periods (Day 1 Base: ₹100, +10%/day up to 30 days max). Order creation and cryptographic HMAC-SHA256 signature verification occur server-side with zero client secrets.
* **📂 Folder Upload — Preserved ZIPs:** Folders are packaged into ZIP archives in the browser (via JSZip), preserving the exact relative directory hierarchy (`MyProject/src/...`), Unicode filenames, and spaces.
* **⏳ Server-Controlled Expiration & 30-Day Hard Limit:** Files are stored for the paid duration up to 30 days max. Server timestamps govern expiration, and an automated background worker deletes expired objects hourly.
* **🔑 File Read & Write Access Checker:** Non-destructive access inspection engine determining file readability, writeability, and directory creation access (`READ_WRITE`, `READ_ONLY`, `WRITABLE`, `READABLE`, `INACCESSIBLE`, `UNKNOWN`). SHA-256 digests remain 100% invariant before and after checks.
* **🛡️ Advanced Universal Integrity Checker:** Centralized format registry covering 70+ developer and media formats with zero false `UNSUPPORTED` outcomes.
* **⚡ Instant Search Engine:** Rapid local file search supporting string queries, category filtering, and fuzzy string matching (`RapidFuzz`).
* **👯 SHA-256 Duplicate Finder:** Two-pass duplicate scanner filtering files by size first, then calculating 64KB chunked SHA-256 cryptographic hashes with safe `send2trash` recycling.
* **📜 Operation History & 1-Click Undo:** Track all moved files in an embedded SQLite database with single-click restore capabilities.
* **🎨 Modern Windows 11 Fluent UI:** Dark & Light themes (`Zinc 900` / `Slate 50`), responsive layout grids, status badges, interactive summary cards, and custom QSS aesthetics.

---

## 🔒 Security Guarantees

1. **No Service-Role or Razorpay Secrets in Client:** The desktop and frontend applications only use the public `SUPABASE_ANON_KEY` and public `RAZORPAY_KEY_ID`.
2. **Private Storage Bucket & User Isolation:** Files are stored under `sortify-files/{user_id}/...` protected by storage RLS policies.
3. **Database Row Level Security (RLS):** All queries enforce `auth.uid() = user_id`.
4. **No Passwords Stored Locally:** Only session JWT tokens are saved; user passwords never touch local databases.
5. **Non-Destructive Local Access Checks:** Local file access checks guarantee 100% SHA-256 hash invariance.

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

### 2. Configure Cloud Storage & Razorpay (Optional)

Copy the environment template:
```bash
cp .env.example .env
```

Fill in your Supabase Project URL, Public Anon Key, and Razorpay Key ID:
```env
SUPABASE_URL=https://your-project-ref.supabase.co
SUPABASE_ANON_KEY=your-supabase-public-anon-key-here
SUPABASE_STORAGE_BUCKET=sortify-files
RAZORPAY_KEY_ID=rzp_test_your_razorpay_key_id
```

Run the database migration in your Supabase SQL Editor:
- [migrations/001_cloud_storage_schema.sql](migrations/001_cloud_storage_schema.sql)

### 3. Launch Application (Single Command Startup)

Only a single command is required:

```bash
python app.py
```

> [!TIP]
> **No Second Terminal Needed:** You do **not** need to manually run `python web/server.py`. When you click **Temporary Cloud Storage** inside Sortify desktop, the application automatically spawns the background web server, verifies readiness asynchronously, and opens the default browser.

---

## 🧪 Testing

Run the full test suite (100% PASS):

```bash
# Cloud Server Manager & Web Cloud tests
python tests/test_cloud_server_manager.py
python tests/test_web_cloud.py
python tests/test_cloud_razorpay.py
python tests/test_cloud_conditional_auth.py
python tests/test_cloud_upload_recovery.py
python tests/test_cloud_zip.py
python tests/test_cloud_billing.py
python tests/test_cloud_models.py
python tests/test_cloud_cleanup.py

# Local Engine test suites
python tests/test_organizer.py
python tests/test_search.py
python tests/test_duplicates.py
python tests/test_access_checker.py
python tests/test_database.py
python tests/test_settings.py
python tests/test_utils.py

# Format & Integrity test suites
python tests/test_format_expansion.py
python tests/test_integrity_advanced.py
python tests/test_integrity.py
```

---

## 📁 Directory Architecture

```
sortify/
├── README.md                   # Main documentation landing page (v3.0.0)
├── HOW_IT_WORKS.md             # Comprehensive User Manual & Operational Guide
├── DESIGN.md                   # System Architecture & Technical Design Document
├── LAYOUT.md                   # UI Layout Hierarchy & HSL QSS Styling System
├── CONTRIBUTING.md             # Developer setup, integrity & cloud extension guide
├── .env.example                # Safe environment configuration template
├── app.py                      # Desktop Application Entry Point (Single Command Startup)
├── config.py                   # Global constants, extensions & category mappings
├── requirements.txt            # Python dependencies
├── database.db                 # Embedded SQLite database (local history, stats, scans)
├── settings.json               # Persistent application settings
├── migrations/                 # PostgreSQL database migrations for Supabase
│   └── 001_cloud_storage_schema.sql
├── web/                        # Sortify Cloud Web Application (v3.0.0)
│   ├── server.py               # Web API Server & Expiration Worker
│   └── public/                 # Static Single-Page Web App
│       ├── index.html          # Web UI layout, auth forms, metrics & dropzone
│       ├── styles.css          # Fluent Dark/Light design system
│       └── app.js              # Supabase Auth, JSZip & Razorpay integration
├── core/                       # Business Logic Layer
│   ├── cloud_server_manager.py # Automatic subprocess manager, port finder & async launcher
│   ├── cloud/                  # Cloud Storage, Auth, Razorpay & ZIP Engine
│   │   ├── config.py           # Cloud settings & env loader with URL normalizer
│   │   ├── models.py           # CloudFile, PaymentRecord, Entitlement, Statuses
│   │   ├── razorpay_engine.py  # Razorpay Order Creation & HMAC-SHA256 Signature Verifier
│   │   ├── zip_engine.py       # Folder ZIP packaging & extractor
│   │   ├── auth.py             # Supabase Auth REST Client & Session Manager
│   │   ├── storage.py          # Supabase Storage REST Client & Signed URLs
│   │   ├── database.py         # Supabase PostgREST Client with RLS
│   │   ├── billing.py          # Server Pricing & Duration Calculator
│   │   ├── cleanup.py          # Idempotent Expiration Cleanup Engine
│   │   └── client.py           # Central CloudManager Singleton
│   ├── access/                 # File Read & Write Access Engine
│   ├── integrity/              # Advanced File & Folder Integrity Engine
│   ├── organizer.py            # Local scanner, organizer & undo engine
│   ├── duplicates.py           # Local SHA-256 duplicate hashing engine
│   ├── search.py               # Instant search & RapidFuzz engine
│   ├── watchdog_engine.py      # Background folder observer
│   └── database.py             # SQLite helper & schema management
├── ui/                         # Desktop Presentation Layer (PySide6 GUI)
│   ├── main_window.py          # Main Window Shell Container (11 pages)
│   ├── sidebar.py              # Navigation Sidebar (with Cloud Hub at index 5)
│   ├── toolbar.py              # Header Toolbar with theme switcher
│   ├── theme.py                # Fluent Dark & Light PySide6 QSS engine
│   ├── cloud_page.py           # Cloud Storage Portal Launcher View (v3.0.0)
│   ├── access_page.py          # File Read & Write Access Checker View
│   ├── integrity_page.py       # Advanced File Integrity Checker View
│   ├── dashboard.py            # Overview Dashboard view
│   └── pages.py                # Local sub-page views
└── tests/                      # Full Test Suite (100% PASS)
    ├── test_web_cloud.py           # Web API, pricing, HMAC signature & JSZip parity tests
    ├── test_cloud_razorpay.py      # Razorpay order generation & HMAC-SHA256 signature
    ├── test_cloud_conditional_auth.py # Zero-friction local mode & conditional auth
    ├── test_cloud_upload_recovery.py  # Failed upload recovery & idempotency
    ├── test_cloud_zip.py           # Folder ZIP compression & extraction parity
    ├── test_cloud_billing.py       # Pricing model & 30-day retention limits
    ├── test_cloud_models.py        # Cloud data models & status transitions
    ├── test_cloud_cleanup.py       # Expiration cleanup simulation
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

This project is open source. See repository license for details.

---

## 👨‍💻 Developer

### Dax Prajapati

Computer Engineering Student & Developer

🌐 **Website:** [https://prajapatidax.co.in](https://prajapatidax.co.in)  
💼 **LinkedIn:** [https://www.linkedin.com/in/dax-prajapati1707](https://www.linkedin.com/in/dax-prajapati1707)  
🐙 **GitHub:** [https://github.com/Prajapatidax](https://github.com/Prajapatidax)  
📦 **Sortify Repository:** [https://github.com/Prajapatidax/sortify](https://github.com/Prajapatidax/sortify)  

---

> **Sortify v3.0.0** — *Razorpay + Conditional Authentication + Temporary Cloud Storage.* ☁️💳📦🛡️
