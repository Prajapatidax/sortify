# Sortify v3.0.0 — How It Works & User Guide

Sortify is an offline-capable, privacy-first desktop application designed to clean up cluttered directories, sort files into structured category trees, verify structural file integrity, inspect file read/write access permissions non-destructively, detect duplicate files, and offer **temporary cloud storage powered by Supabase Auth, PostgreSQL, private Storage, and Razorpay Payments**.

---

## 📖 Table of Contents
1. [Single Command Startup (`python app.py`)](#1-single-command-startup-python-apppy)
2. [Zero-Friction Local Mode (100% Free & Offline)](#2-zero-friction-local-mode-100-free--offline)
3. [Automatic Cloud Web Server Launcher](#3-automatic-cloud-web-server-launcher)
4. [Supabase Authentication & Email Verification](#4-supabase-authentication--email-verification)
5. [Razorpay Payment Checkout & Cryptographic Verification](#5-razorpay-payment-checkout--cryptographic-verification)
6. [Browser-Based Folder Packaging (JSZip)](#6-browser-based-folder-packaging-jszip)
7. [Server-Side Pricing & 30-Day Expiration Lifecycle](#7-server-side-pricing--30-day-expiration-lifecycle)
8. [Automatic File Organization (Local)](#8-automatic-file-organization-local)
9. [Advanced Universal Integrity Checker](#9-advanced-universal-integrity-checker)
10. [File Read & Write Access Checker](#10-file-read--write-access-checker)
11. [Duplicate Detection & Hash Cleanup](#11-duplicate-detection--hash-cleanup)
12. [Instant Search & Fuzzy Matching](#12-instant-search--fuzzy-matching)
13. [Operation History & 1-Click Undo](#13-operation-history--1-click-undo)

---

## 1. Single Command Startup (`python app.py`)

Sortify requires only a single terminal command:

```bash
python app.py
```

You do **not** need to open a second terminal or manually execute `python web/server.py`. When you click **Temporary Cloud Storage** inside Sortify desktop, the application automatically spawns the background web server, verifies readiness asynchronously, and opens the default browser.

---

## 2. Zero-Friction Local Mode (100% Free & Offline)

Sortify never asks users to create an account just to organize their files. Opening the application, organizing files, searching, duplicate scanning, integrity verification, access inspection, viewing history, undoing moves, and real-time folder monitoring are **100% free and work completely offline without an internet connection**.

---

## 3. Automatic Cloud Web Server Launcher

* **Lazy Subprocess Spawning:** The local cloud web server (`web/server.py`) is started on demand when the user accesses the Cloud Storage tab or clicks `[ 🚀 Open Sortify Cloud in Browser ]`.
* **Port Conflict Resolution:** Checks if port 5000 is open; automatically switches to the next free port if occupied by a foreign application.
* **Double-Start Protection:** State guards prevent multiple server processes on rapid clicks.
* **Graceful Process Shutdown:** When Sortify desktop exits, the child web server is gracefully terminated.

---

## 4. Supabase Authentication & Email Verification

Authentication occurs strictly in the web browser:
1. **User Registration & Login:** Handled natively by **Supabase Auth**. Users register with Email + Password.
2. **Email Verification:** Supabase Auth delivers confirmation links and verification tokens.
3. **Email Verification Guard:** Unverified users must verify their email before performing cloud uploads.

---

## 5. Razorpay Payment Checkout & Cryptographic Verification

1. **Order Creation:** The backend calculates the exact price quote (Day 1 Base: ₹100, +10%/day up to 30 days max) and generates a Razorpay Order ID.
2. **Standard Web Checkout:** The browser opens the Razorpay standard modal (`https://checkout.razorpay.com/v1/checkout.js`).
3. **Server-Side Signature Verification:** After payment, the backend computes the HMAC-SHA256 signature (`order_id|payment_id`) with the server secret key to verify payment authenticity.
4. **Zero Secret Leakage:** `RAZORPAY_KEY_SECRET` never leaves the backend environment.

---

## 6. Browser-Based Folder Packaging (JSZip)

When a user selects a folder for cloud upload:
1. **In-Browser Compression:** The web application reads selected directory entries (`webkitRelativePath`) and compresses the entire tree into a `.zip` archive using `JSZip` without consuming server memory.
2. **Relative Path Preservation:** Every subfolder and file retains its exact relative path (`MyProject/src/main.py`).
3. **Direct Supabase Upload:** Uploads directly to private storage buckets (`sortify-files/{user_id}/{file_id}/...`) with Row Level Security.

---

## 7. Server-Side Pricing & 30-Day Expiration Lifecycle

### Pricing Model:
- **Day 1 Base Charge:** ₹100.00
- **Days 2 to 30:** +10% of base charge (₹10.00) per additional day.
- **Example:** 1 Day = ₹100, 7 Days = ₹160, 30 Days = ₹390.

### Retention & Expiration Rules:
1. **Hard 30-Day Limit:** Maximum temporary storage lifetime is 30 days.
2. **Authoritative Server Time:** Expiration is determined using UTC server timestamps (`expires_at`), not client clocks.
3. **Hourly Cleanup Worker:** Server background thread unlinks and permanently deletes expired storage objects.

---

## 8. Automatic File Organization (Local)

- **Scan Directory:** Analyzes extensions and categorizes files into Programming, Images, Documents, Videos, Audio, Archives, and System files.
- **Move & Copy Modes:** Flexible organization options with collision avoidance renaming (`file_1.txt`).
- **1-Click Undo:** Reverts moves instantly from the embedded SQLite history log.

---

## 9. Advanced Universal Integrity Checker

- Validates 70+ file formats with deep structural inspection (PDF, GLB, PE, ZIP, SQLite, Images, Office, Media).
- Smart classification: `HEALTHY`, `WARNING`, `CORRUPTED`, `UNREADABLE`, `EMPTY`, `UNKNOWN FORMAT`.
- Non-destructive and thread-safe.

---

## 10. File Read & Write Access Checker

- Determines real-world file access: `READ_WRITE`, `READ_ONLY`, `WRITABLE`, `READABLE`, `INACCESSIBLE`.
- SHA-256 digests remain 100% invariant before and after checks.
- Recursive folder permissions scanning with CSV and JSON exports.
