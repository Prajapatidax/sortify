# Sortify v2.0.5 — How It Works & User Guide

Sortify is an offline, privacy-first desktop application designed to clean up cluttered directories, sort files into structured category trees, verify structural file integrity, inspect file read/write access permissions non-destructively, detect duplicate files, and provide instantaneous search.

This guide explains step-by-step how each function works under the hood and how to use it.

---

## 📖 Table of Contents
1. [Automatic File Organization](#1-automatic-file-organization)
2. [Advanced File & Folder Integrity Checker](#2-advanced-file--folder-integrity-checker)
3. [File Read & Write Access Checker](#3-file-read--write-access-checker)
4. [Duplicate Detection & Hash Cleanup](#4-duplicate-detection--hash-cleanup)
5. [Instant Search & Fuzzy Matching](#5-instant-search--fuzzy-matching)
6. [Operation History & 1-Click Undo](#6-operation-history--1-click-undo)
7. [Real-time Folder Watchdog Monitoring](#7-real-time-folder-watchdog-monitoring)
8. [Settings & Persistence](#8-settings--persistence)

---

## 1. Automatic File Organization

### How It Works Under the Hood
1. **Directory Scanning:** The application recursively walks through the chosen source folder (`os.walk`), skipping system and hidden files if `ignore_hidden` is active.
2. **Category Determination:** Each file's extension is checked against the global `EXTENSION_MAP` registry in [config.py](file:///d:/DAX/Sortify/config.py):
   - `.png` ➔ `Images / PNG`
   - `.pdf` ➔ `Documents / PDF`
   - `.tsx` ➔ `Programming / TypeScript`
   - `.db`  ➔ `Development / Database`
   - Unrecognized extensions are categorized under `Others / [EXT]`.
3. **Collision Handling (`safe_overwrite`):** Automatically appends sequential numbers (e.g. `document (1).pdf`) to prevent accidental overwrites.

---

## 2. Advanced File & Folder Integrity Checker

### How It Works Under the Hood
Sortify features a centralized format registry ([core/integrity/formats.py](file:///d:/DAX/Sortify/core/integrity/formats.py)) covering 70+ file formats with zero false `UNSUPPORTED` outcomes.
- **Executables (`.exe`, `.dll`):** Verified using MZ DOS header + PE header offset inspection without code execution.
- **WebAssembly (`.wasm`):** Verified using `\0asm` magic header and section boundary checks without execution.
- **Python Pickles (`.pkl`):** Inspected using `pickletools.genops()` opcode stream walking. Never calls `pickle.load()`.
- **Databases (`.db`):** Opened in read-only mode (`PRAGMA quick_check`).

---

## 3. File Read & Write Access Checker

### How It Works Under the Hood
Sortify includes a cross-platform access inspection engine ([core/access/](file:///d:/DAX/Sortify/core/access/)) that evaluates three distinct access properties for single files, file batches, or entire folder trees recursively:

1. **File Readability (`readable: bool`):** Safe read probe (`open(path, "rb")`) reading up to 1KB probe without loading entire file into RAM.
2. **File Writeability (`writable: bool`):** Non-destructive write evaluation. Opens file in update mode (`r+b`) to test write handle without modifying file content.
3. **Containing Directory Writeability (`directory_writable: bool`):** Tests if containing directory permits file creation by writing a temporary collision-resistant test file (`.sortify_access_test_<uuid>.tmp`), flushing, and deleting immediately.

#### 100% Non-Destructive Guarantee:
Target user files are **NEVER** modified, truncated, appended to, or renamed during access checks! Content SHA-256 digests remain 100% identical before and after checks.

---

## 4. Duplicate Detection & Hash Cleanup

1. **Pass 1 — Size Pre-filtering:** Groups files by byte size. Unique sizes are skipped immediately.
2. **Pass 2 — SHA-256 Hashing:** Computes 64KB chunked SHA-256 cryptographic hashes for identical-size files.
3. **Recycle Bin Safety:** Deletes selected duplicates safely via `send2trash`.

---

## 5. Instant Search & Fuzzy Matching

1. **Fuzzy String Matching (`RapidFuzz`):** Matches filenames and extensions using partial ratio scoring.
2. **Category Filtering:** Restricts searches to specific file categories.

---

## 6. Operation History & 1-Click Undo

- Logs every operation to SQLite `history` database table.
- Clicking Undo moves files back to their original paths cleanly.

---

## 7. Real-time Folder Watchdog Monitoring

- Listens for `FileCreatedEvent` signals via `watchdog` and auto-sorts incoming files into category folders.

---

## 8. Settings & Persistence

- Toggle between Dark (`Zinc 900`) and Light (`Slate 50`) themes.
- Saves configuration in `settings.json` and database records in `database.db`.
