# Sortify — How It Works & User Guide

Sortify is an offline, privacy-first desktop application designed to clean up cluttered directories by sorting files into structured category trees, detecting duplicate files, and providing instantaneous search.

This guide explains step-by-step how each function works under the hood and how to use it.

---

## 📖 Table of Contents
1. [Automatic File Organization](#1-automatic-file-organization)
2. [Duplicate Detection & Hash Cleanup](#2-duplicate-detection--hash-cleanup)
3. [Instant Search & Fuzzy Matching](#3-instant-search--fuzzy-matching)
4. [Operation History & 1-Click Undo](#4-operation-history--1-click-undo)
5. [Real-time Folder Watchdog Monitoring](#5-real-time-folder-watchdog-monitoring)
6. [Settings & Persistence](#6-settings--persistence)

---

## 1. Automatic File Organization

### How It Works Under the Hood
1. **Directory Scanning:** The application recursively walks through the chosen source folder (`os.walk`), skipping system and hidden files if `ignore_hidden` is active.
2. **Category Determination:** Each file's extension (e.g., `.png`, `.pdf`, `.py`) is checked against the global `EXTENSION_MAP` registry in [config.py](file:///d:/DAX/Sortify/config.py):
   - `.png` ➔ `Images / PNG`
   - `.pdf` ➔ `Documents / PDF`
   - `.py`  ➔ `Programming / Python`
   - Unrecognized extensions are categorized under `Others / [EXT]`.
3. **Target Subdirectory Generation:** Subdirectories are automatically created at `Destination / Category / Subcategory /`.
4. **Collision Handling (`safe_overwrite`):** If a target file already exists at the destination, Sortify automatically appends sequential numbers (e.g. `document (1).pdf`, `document (2).pdf`) to prevent accidental overwrites.
5. **Database Audit Logging:** Every moved or copied file is recorded in the SQLite `history` database table.

### User Workflow
1. Click **File Organizer** in the left sidebar.
2. Click **📁 Browse** (or drag & drop a folder) to select the source directory.
3. (Optional) Select a separate target destination folder and choose **Move** or **Copy** mode.
4. Click **🔍 Scan Files** to review the file table preview.
5. Click **⚡ Organize Now** to sort the files.

---

## 2. Duplicate Detection & Hash Cleanup

### How It Works Under the Hood
1. **Pass 1 — Size Pre-filtering:** Sortify inspects all files in the target directory and groups them by byte size. Files with unique file sizes are skipped immediately.
2. **Pass 2 — SHA-256 Hashing:** For files sharing identical byte sizes, Sortify reads file contents in 64KB binary chunks and calculates a cryptographic SHA-256 hash digest. Files sharing the same hash signature are confirmed as 100% byte-for-byte identical duplicates.
3. **Safe Cleanup via Recycle Bin:** When cleaning selected duplicates, files are moved to the Windows Recycle Bin using `send2trash` rather than permanently deleting bytes, allowing safe recovery if needed.

### User Workflow
1. Click **Duplicate Finder** in the left sidebar.
2. Select a folder and click **✨ Start Hash Scan**.
3. Review the duplicate file groups (`[Original]` items are left unchecked; `[Copy]` items are checked by default).
4. Click **🗑️ Clean Selected Duplicates** to send unwanted copies to the Recycle Bin and reclaim storage space.

---

## 3. Instant Search & Fuzzy Matching

### How It Works Under the Hood
1. **Query Processing:** Search queries are matched against filenames, paths, and extension types.
2. **Fuzzy String Matching (`RapidFuzz`):** When `fuzzy_search` is enabled, partial ratio string matching scores candidate filenames against search terms to catch typos and approximate names.
3. **Category Filtering:** Matches can be constrained to specific categories (e.g., searching only within `Programming` or `Documents`).
4. **Instant File Opening:** Double-clicking any search result invokes Qt's `QDesktopServices.openUrl`, launching the file or revealing it in Windows Explorer.

### User Workflow
1. Click **Search Engine** in the left sidebar.
2. Select a target directory to search.
3. Type keywords, filenames, or extension names into the search bar.
4. Filter by category if desired, then click **🔍 Search**.
5. Double-click any result row to open the file.

---

## 4. Operation History & 1-Click Undo

### How It Works Under the Hood
1. **Transaction Audit Trail:** Every operation logs the source path, destination path, operation type (`move` or `copy`), category, timestamp, and status to the SQLite `history` table.
2. **Restoration Logic:** When an undo operation is triggered, Sortify moves the file from `dest_path` back to its original `source_path` (re-creating parent directories if necessary) and updates `is_undone = 1` in the database.

### User Workflow
1. Click **Operation History** in the left sidebar.
2. Review past organization records.
3. Click **↩️ Undo Last Operation** to instantly restore moved files to their original location.

---

## 5. Real-time Folder Watchdog Monitoring

### How It Works Under the Hood
1. **Background File Observer:** Uses the `watchdog` library to listen for `FileCreatedEvent` signals in monitored directories.
2. **Auto-Sorting Pipeline:** When a new file is dropped into a watched folder (e.g. `Downloads`), Watchdog waits for write completion, determines the category, and moves the file into its respective organized category subfolder automatically.

### User Workflow
1. Navigate to **Settings**.
2. Check **Enable Watchdog real-time folder monitoring on startup**.
3. Click **💾 Save Preferences**.

---

## 6. Settings & Persistence

- **Theme Switching:** Toggle between **Dark Mode** (`Zinc 900`) and **Light Mode** (`Slate 50`) instantly.
- **JSON & SQLite Storage:** Application settings are saved to `settings.json` and database metrics are saved to `database.db`.
