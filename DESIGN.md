# Sortify v3.0.0 — System Design & Architecture Document

Sortify is a production-ready desktop and web hybrid application built with **Python 3.12+**, **PySide6 (Qt6)**, and a dedicated **Cloud Web Application**. This document details the software architecture, process lifecycle management, Supabase Cloud Storage, Razorpay payment processing, HMAC-SHA256 signature verification, JSZip preservation engine, concurrency model, data persistence schema, and security guarantees.

---

## 🏗 Architecture Overview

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

---

## 🔒 Security & Credential Isolation Architecture

```text
                 SORTIFY
                    │
          ┌─────────┴─────────┐
          │                   │
       DESKTOP              BROWSER
          │                   │
          └─────────┬─────────┘
                    │
               BACKEND (web/server.py)
                    │
               ┌────┴────┐
               │ web/.env│
               │         │
               ├─ Supabase Service Role Key
               └─ Razorpay Secret
```

### 1. Private Secrets (Strictly Backend-Only)
The following credentials exist **only on the server/backend environment** and are never exposed to the desktop client or browser JavaScript:
- `SUPABASE_SERVICE_ROLE_KEY`: Used only for server-side administrative jobs and storage cleanup.
- `RAZORPAY_KEY_SECRET`: Used exclusively on the backend to verify HMAC-SHA256 signatures (`order_id|payment_id`).

### 2. Public Configuration Whitelist
The browser frontend only receives safe public configuration from `GET /api/config`:
```json
{
  "supabase_url": "https://<ref>.supabase.co",
  "supabase_anon_key": "eyJ...",
  "storage_bucket": "sortify-files",
  "razorpay_key_id": "rzp_test_...",
  "base_price_inr": 100.0,
  "daily_extension_rate": 0.10,
  "max_storage_days": 30
}
```

---

## 🧩 Cloud Subsystem Components

### 1. `CloudServerManager` (`core/cloud_server_manager.py`)
- **Lazy Subprocess Spawner:** Spawns `sys.executable web/server.py` on demand when the user clicks Temporary Cloud Storage.
- **Port Conflict Discovery:** Checks whether default port 5000 is open or bound. Reuses if already our server; dynamically selects the next available port if occupied by a foreign process.
- **Double-Start Concurrency Guard:** State machine (`NOT_RUNNING`, `STARTING`, `RUNNING`, `FAILED`, `STOPPING`) prevents duplicate process creation on rapid clicks.
- **Asynchronous PySide6 Launcher (`CloudServerLauncherWorker`):** Runs readiness polling on a background `QThread` without freezing the GUI.
- **Graceful Process Shutdown:** Hooked to `MainWindow.closeEvent` and `atexit` in `app.py` to terminate the child server process when Sortify exits.

### 2. `CloudWebBackend` (`web/server.py`)
- REST APIs:
  - `GET /api/health`: Lightweight health check probe.
  - `GET /api/config`: Returns public client configuration.
  - `POST /api/payment/create-order`: Calculates server-authoritative price and creates Razorpay Order.
  - `POST /api/payment/verify`: Verifies Razorpay HMAC-SHA256 signature using `RAZORPAY_KEY_SECRET`.
  - `POST /api/upload/complete`: Registers file metadata in `public.cloud_files`.
  - `GET /api/files`: Lists active cloud files for authenticated user.
  - `GET /api/files/{id}/download-url`: Generates signed download URL valid for 1 hour.
  - `POST /api/files/{id}/extend`: Purchases additional storage duration up to 30 days max.
  - `DELETE /api/files/{id}`: Deletes file from Supabase storage and database.
  - `GET /api/stats`: Returns user storage statistics.
- **Background Expiration Cleaner:** Hourly background thread that deletes expired storage objects and soft-deletes DB records.

### 3. `Frontend SPA` (`web/public/`)
- Single-page application built with modern HTML5, CSS3, and JavaScript.
- Uses `JSZip` in browser to compress entire directory structures (`MyProject/src/...`) before upload, eliminating server disk consumption.
- Integrates standard Razorpay Checkout JS modal.

---

## 🗄 Database Schema & PostgreSQL Migrations

### Tables (`migrations/001_cloud_storage_schema.sql`):
1. `public.profiles`: Stores user metadata (`id`, `email`, `display_name`, `storage_used`, `created_at`).
2. `public.cloud_files`: Stores cloud file metadata (`id`, `user_id`, `original_name`, `storage_path`, `file_size`, `is_zip`, `expires_at`, `status`, `sha256`).
3. `public.payments`: Stores payment records (`id`, `user_id`, `razorpay_order_id`, `razorpay_payment_id`, `razorpay_signature`, `amount`, `status`).
4. `public.storage_entitlements`: Stores duration entitlements (`id`, `user_id`, `cloud_file_id`, `amount_paid`, `storage_days`, `expires_at`, `status`).

---

## ⚡ Concurrency & Thread Safety
1. **Local Desktop (PySide6):**
   - Background `QThread` workers for File Organizing, Duplicate Hashing, Integrity Scans, and Server Launching.
   - Zero GUI freezes or unresponsive application states.
2. **Cloud Web Server:**
   - Multi-threaded Python HTTP Server with background expiration sweep thread.
