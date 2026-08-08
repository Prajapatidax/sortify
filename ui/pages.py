"""
Sortify - Sub-Page Views (Organize, Search, Duplicates, History, Statistics, Settings, About)
Fully connected PySide6 UI with background QThread workers.
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QListWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QMessageBox, QProgressBar, QAbstractItemView
)
from PySide6.QtCore import Qt, Signal, QThread, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent

from config import APP_NAME, APP_VERSION, APP_AUTHOR, APP_DESCRIPTION
from core.models import FileInfo, SearchFilter, OrganizationOperation, DuplicateGroup
from core.organizer import scan_directory, organize_files, undo_operation
from core.duplicates import find_duplicates, delete_duplicates
from core.search import search_files
from core.watchdog_engine import WatchdogService
from core.database import DatabaseManager
from core.settings import SettingsManager
from core.utils import format_bytes, logger


# ----------------------------------------------------------------------
# Background QThread Worker Classes
# ----------------------------------------------------------------------

class ScanWorker(QThread):
    finished_signal = Signal(list)

    def __init__(self, source_dir: str, ignore_hidden: bool = True):
        super().__init__()
        self.source_dir = source_dir
        self.ignore_hidden = ignore_hidden

    def run(self):
        files = scan_directory(self.source_dir, self.ignore_hidden)
        self.finished_signal.emit(files)


class OrganizeWorker(QThread):
    finished_signal = Signal(list, int, int)  # (operations, count, bytes)

    def __init__(self, files: List[FileInfo], target_dir: str, mode: str, safe_overwrite: bool):
        super().__init__()
        self.files = files
        self.target_dir = target_dir
        self.mode = mode
        self.safe_overwrite = safe_overwrite

    def run(self):
        ops, count, total_bytes = organize_files(
            self.files, self.target_dir, mode=self.mode, safe_overwrite=self.safe_overwrite
        )
        self.finished_signal.emit(ops, count, total_bytes)


class DuplicateWorker(QThread):
    progress_signal = Signal(int, str)
    finished_signal = Signal(list)

    def __init__(self, search_dir: str, ignore_hidden: bool = True):
        super().__init__()
        self.search_dir = search_dir
        self.ignore_hidden = ignore_hidden

    def run(self):
        def cb(pct, name):
            self.progress_signal.emit(pct, name)

        groups = find_duplicates(self.search_dir, self.ignore_hidden, progress_callback=cb)
        self.finished_signal.emit(groups)


class SearchWorker(QThread):
    finished_signal = Signal(list)

    def __init__(self, search_dir: str, search_filter: SearchFilter):
        super().__init__()
        self.search_dir = search_dir
        self.search_filter = search_filter

    def run(self):
        results = search_files(self.search_dir, self.search_filter)
        self.finished_signal.emit(results)


# ----------------------------------------------------------------------
# Base Page Layout Container
# ----------------------------------------------------------------------

class BasePage(QWidget):
    """Base generic page container with header and card layout."""

    def __init__(self, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        
        card = QFrame()
        card.setProperty("class", "card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 24, 24, 24)
        
        lbl_title = QLabel(title)
        lbl_title.setObjectName("HeaderTitle")
        
        lbl_sub = QLabel(subtitle)
        lbl_sub.setObjectName("MutedText")
        
        card_layout.addWidget(lbl_title)
        card_layout.addWidget(lbl_sub)
        card_layout.addSpacing(16)
        
        self.content_layout = QVBoxLayout()
        card_layout.addLayout(self.content_layout)
        
        layout.addWidget(card)


# ----------------------------------------------------------------------
# 1. File Organizer Page
# ----------------------------------------------------------------------

class OrganizePage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            "File Organizer",
            "Select source & destination folders to automatically sort files into clean category subdirectories.",
            parent
        )
        self.scanned_files: List[FileInfo] = []
        self.settings_mgr = SettingsManager()
        self.setAcceptDrops(True)
        self._init_content()

    def _init_content(self):
        # Source Folder Input
        src_box = QHBoxLayout()
        src_label = QLabel("Source Folder:")
        src_label.setFixedWidth(120)
        self.path_input = QLineEdit()
        self.path_input.setPlaceholderText("Select or drag & drop source directory path...")
        btn_browse = QPushButton("📁 Browse")
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._browse_source_folder)

        src_box.addWidget(src_label)
        src_box.addWidget(self.path_input)
        src_box.addWidget(btn_browse)
        self.content_layout.addLayout(src_box)

        # Destination Folder Input & Mode Selector
        dest_box = QHBoxLayout()
        dest_label = QLabel("Destination:")
        dest_label.setFixedWidth(120)
        self.dest_input = QLineEdit()
        self.dest_input.setPlaceholderText("Leave empty to organize inside source folder...")
        btn_browse_dest = QPushButton("📁 Select Target")
        btn_browse_dest.setCursor(Qt.PointingHandCursor)
        btn_browse_dest.clicked.connect(self._browse_dest_folder)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Move", "Copy"])
        self.mode_combo.setCurrentText(self.settings_mgr.get("operation_mode", "Move"))

        dest_box.addWidget(dest_label)
        dest_box.addWidget(self.dest_input, 2)
        dest_box.addWidget(btn_browse_dest)
        dest_box.addWidget(QLabel("Mode:"))
        dest_box.addWidget(self.mode_combo)
        self.content_layout.addLayout(dest_box)

        self.content_layout.addSpacing(10)

        # Status & Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setVisible(False)
        self.content_layout.addWidget(self.progress_bar)

        self.status_info = QLabel("Ready to scan directory.")
        self.status_info.setObjectName("MutedText")
        self.content_layout.addWidget(self.status_info)

        # Preview Table
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["File Name", "Extension", "Category", "Size", "Target Folder"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.content_layout.addWidget(self.table)

        # Action Bar
        act_bar = QHBoxLayout()
        self.btn_scan = QPushButton("🔍 Scan Files")
        self.btn_scan.setCursor(Qt.PointingHandCursor)
        self.btn_scan.clicked.connect(self._start_scan)

        self.btn_organize = QPushButton("⚡ Organize Now")
        self.btn_organize.setObjectName("PrimaryButton")
        self.btn_organize.setCursor(Qt.PointingHandCursor)
        self.btn_organize.clicked.connect(self._start_organize)

        act_bar.addStretch()
        act_bar.addWidget(self.btn_scan)
        act_bar.addWidget(self.btn_organize)
        self.content_layout.addLayout(act_bar)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isdir(path):
                self.path_input.setText(path)
                self._start_scan()
                break

    def _browse_source_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Source Directory")
        if folder:
            self.path_input.setText(folder)
            self._start_scan()

    def _browse_dest_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Target Organized Directory")
        if folder:
            self.dest_input.setText(folder)

    def _start_scan(self):
        source = self.path_input.text().strip()
        if not source or not os.path.isdir(source):
            QMessageBox.warning(self, "Invalid Source", "Please select a valid source folder first.")
            return

        self.status_info.setText("Scanning folder...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.btn_scan.setEnabled(False)

        ignore_hidden = self.settings_mgr.get("ignore_hidden", True)
        self.scan_worker = ScanWorker(source, ignore_hidden=ignore_hidden)
        self.scan_worker.finished_signal.connect(self._on_scan_finished)
        self.scan_worker.start()

    def _on_scan_finished(self, files: List[FileInfo]):
        self.scanned_files = files
        self.progress_bar.setVisible(False)
        self.btn_scan.setEnabled(True)

        self.table.setRowCount(0)
        target_base = self.dest_input.text().strip() or self.path_input.text().strip()

        for f in files:
            row = self.table.rowCount()
            self.table.insertRow(row)

            target_sub = f"{f.category}/{f.subcategory}"

            self.table.setItem(row, 0, QTableWidgetItem(f.filename))
            self.table.setItem(row, 1, QTableWidgetItem(f.extension or "-"))
            self.table.setItem(row, 2, QTableWidgetItem(f.category))
            self.table.setItem(row, 3, QTableWidgetItem(format_bytes(f.size)))
            self.table.setItem(row, 4, QTableWidgetItem(target_sub))

        self.status_info.setText(f"Found {len(files)} files ready for organization.")

    def _start_organize(self):
        if not self.scanned_files:
            QMessageBox.warning(self, "No Files", "Please scan a folder first before organizing.")
            return

        source = self.path_input.text().strip()
        target = self.dest_input.text().strip() or source
        mode = self.mode_combo.currentText()
        safe_overwrite = self.settings_mgr.get("safe_overwrite", True)

        self.status_info.setText(f"Executing {mode} operation...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.btn_organize.setEnabled(False)

        self.organize_worker = OrganizeWorker(self.scanned_files, target, mode, safe_overwrite)
        self.organize_worker.finished_signal.connect(self._on_organize_finished)
        self.organize_worker.start()

    def _on_organize_finished(self, ops: list, count: int, total_bytes: int):
        self.progress_bar.setVisible(False)
        self.btn_organize.setEnabled(True)
        self.scanned_files = []
        self.table.setRowCount(0)

        formatted_size = format_bytes(total_bytes)
        self.status_info.setText(f"Successfully organized {count} files ({formatted_size}).")
        QMessageBox.information(
            self,
            "Organization Complete",
            f"🎉 Success!\nOrganized {count} files ({formatted_size}).\nAll operations logged to History."
        )


# ----------------------------------------------------------------------
# 2. Instant Search Engine Page
# ----------------------------------------------------------------------

class SearchPage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            "Instant Search Engine",
            "Search files by name, extension, category, or rapid fuzzy matching.",
            parent
        )
        self._init_content()

    def _init_content(self):
        # Target folder picker
        target_bar = QHBoxLayout()
        self.search_dir_input = QLineEdit()
        self.search_dir_input.setPlaceholderText("Select directory to search (or leave empty for root)...")
        btn_browse = QPushButton("📁 Browse")
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._browse_search_dir)

        target_bar.addWidget(QLabel("Target Directory:"))
        target_bar.addWidget(self.search_dir_input, 2)
        target_bar.addWidget(btn_browse)
        self.content_layout.addLayout(target_bar)

        # Search Controls
        search_bar = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Type filename, keyword, or extension (e.g. .png)...")
        self.search_box.returnPressed.connect(self._run_search)

        self.cat_combo = QComboBox()
        self.cat_combo.addItems([
            "All Categories", "Programming", "Images", "Videos",
            "Audio", "Documents", "Archives", "Executables"
        ])

        btn_search = QPushButton("🔍 Search")
        btn_search.setObjectName("PrimaryButton")
        btn_search.setCursor(Qt.PointingHandCursor)
        btn_search.clicked.connect(self._run_search)

        search_bar.addWidget(self.search_box, 3)
        search_bar.addWidget(self.cat_combo, 1)
        search_bar.addWidget(btn_search, 1)
        self.content_layout.addLayout(search_bar)

        self.status_lbl = QLabel("Enter a query and click Search.")
        self.status_lbl.setObjectName("MutedText")
        self.content_layout.addWidget(self.status_lbl)

        # Results Table
        self.results_table = QTableWidget(0, 4)
        self.results_table.setHorizontalHeaderLabels(["Filename", "Category", "Size", "Full Path"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results_table.doubleClicked.connect(self._open_selected_file)
        self.content_layout.addWidget(self.results_table)

    def _browse_search_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Search Directory")
        if folder:
            self.search_dir_input.setText(folder)

    def _run_search(self):
        search_dir = self.search_dir_input.text().strip() or str(Path.home())
        query = self.search_box.text().strip()
        cat = self.cat_combo.currentText()

        s_filter = SearchFilter(query=query, category=cat, fuzzy_search=True)
        self.status_lbl.setText("Searching files...")

        self.search_worker = SearchWorker(search_dir, s_filter)
        self.search_worker.finished_signal.connect(self._on_search_finished)
        self.search_worker.start()

    def _on_search_finished(self, results: List[FileInfo]):
        self.results_table.setRowCount(0)
        for f in results:
            row = self.results_table.rowCount()
            self.results_table.insertRow(row)

            self.results_table.setItem(row, 0, QTableWidgetItem(f.filename))
            self.results_table.setItem(row, 1, QTableWidgetItem(f.category))
            self.results_table.setItem(row, 2, QTableWidgetItem(format_bytes(f.size)))
            self.results_table.setItem(row, 3, QTableWidgetItem(f.path))

        self.status_lbl.setText(f"Found {len(results)} matching items. (Double-click to open file location)")

    def _open_selected_file(self):
        row = self.results_table.currentRow()
        if row >= 0:
            path_item = self.results_table.item(row, 3)
            if path_item:
                file_path = path_item.text()
                QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))


# ----------------------------------------------------------------------
# 3. Duplicate File Finder Page
# ----------------------------------------------------------------------

class DuplicatePage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            "Duplicate File Finder",
            "High-speed SHA256 cryptographic hashing to identify exact duplicate files across your storage.",
            parent
        )
        self.duplicate_groups: List[DuplicateGroup] = []
        self._init_content()

    def _init_content(self):
        # Target folder picker
        target_bar = QHBoxLayout()
        self.dir_input = QLineEdit()
        self.dir_input.setPlaceholderText("Select folder to scan for duplicates...")
        btn_browse = QPushButton("📁 Browse")
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(self._browse_folder)

        target_bar.addWidget(QLabel("Target Directory:"))
        target_bar.addWidget(self.dir_input, 2)
        target_bar.addWidget(btn_browse)
        self.content_layout.addLayout(target_bar)

        # Control Bar
        ctrl_bar = QHBoxLayout()
        btn_scan = QPushButton("✨ Start Hash Scan")
        btn_scan.setObjectName("PrimaryButton")
        btn_scan.setCursor(Qt.PointingHandCursor)
        btn_scan.clicked.connect(self._start_scan)

        btn_delete_dups = QPushButton("🗑️ Clean Selected Duplicates")
        btn_delete_dups.setCursor(Qt.PointingHandCursor)
        btn_delete_dups.clicked.connect(self._clean_selected_duplicates)

        ctrl_bar.addWidget(btn_scan)
        ctrl_bar.addStretch()
        ctrl_bar.addWidget(btn_delete_dups)
        self.content_layout.addLayout(ctrl_bar)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(8)
        self.progress_bar.setVisible(False)
        self.content_layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("Select a directory and click Start Hash Scan.")
        self.status_lbl.setObjectName("MutedText")
        self.content_layout.addWidget(self.status_lbl)

        # Table
        self.dup_table = QTableWidget(0, 5)
        self.dup_table.setHorizontalHeaderLabels(["Select", "File Name", "Hash Signature (SHA256)", "File Size", "Path"])
        self.dup_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.content_layout.addWidget(self.dup_table)

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Directory for Duplicate Scan")
        if folder:
            self.dir_input.setText(folder)

    def _start_scan(self):
        target = self.dir_input.text().strip()
        if not target or not os.path.isdir(target):
            QMessageBox.warning(self, "Invalid Target", "Please select a valid folder for duplicate scanning.")
            return

        self.status_lbl.setText("Computing SHA-256 hashes...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        self.dup_worker = DuplicateWorker(target)
        self.dup_worker.progress_signal.connect(self._on_progress)
        self.dup_worker.finished_signal.connect(self._on_scan_finished)
        self.dup_worker.start()

    def _on_progress(self, pct: int, name: str):
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(f"Hashing: {name}")

    def _on_scan_finished(self, groups: List[DuplicateGroup]):
        self.duplicate_groups = groups
        self.progress_bar.setVisible(False)
        self.dup_table.setRowCount(0)

        total_dups = 0
        total_waste_bytes = 0

        for group in groups:
            # First file is kept as original, subsequent files are marked as duplicates
            for idx, file_info in enumerate(group.files):
                row = self.dup_table.rowCount()
                self.dup_table.insertRow(row)

                chk_item = QTableWidgetItem()
                chk_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                # Check duplicate copies by default, leave original unchecked
                chk_item.setCheckState(Qt.Checked if idx > 0 else Qt.Unchecked)

                self.dup_table.setItem(row, 0, chk_item)
                self.dup_table.setItem(row, 1, QTableWidgetItem(file_info.filename + (" [Original]" if idx == 0 else " [Copy]")))
                self.dup_table.setItem(row, 2, QTableWidgetItem(group.sha256_hash[:16] + "..."))
                self.dup_table.setItem(row, 3, QTableWidgetItem(format_bytes(file_info.size)))
                self.dup_table.setItem(row, 4, QTableWidgetItem(file_info.path))

                if idx > 0:
                    total_dups += 1
                    total_waste_bytes += file_info.size

        formatted_waste = format_bytes(total_waste_bytes)
        self.status_lbl.setText(f"Found {len(groups)} duplicate sets ({total_dups} duplicate copies, {formatted_waste} reclaimable space).")

    def _clean_selected_duplicates(self):
        paths_to_delete = []
        for row in range(self.dup_table.rowCount()):
            chk_item = self.dup_table.item(row, 0)
            if chk_item and chk_item.checkState() == Qt.Checked:
                path_item = self.dup_table.item(row, 4)
                if path_item:
                    paths_to_delete.append(path_item.text())

        if not paths_to_delete:
            QMessageBox.information(self, "No Selection", "No duplicate files selected for removal.")
            return

        reply = QMessageBox.question(
            self,
            "Confirm Cleanup",
            f"Are you sure you want to move {len(paths_to_delete)} duplicate files to the Recycle Bin?",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            deleted_count, freed_bytes = delete_duplicates(paths_to_delete, use_trash=True)
            QMessageBox.information(
                self,
                "Cleanup Complete",
                f"🗑️ Successfully removed {deleted_count} duplicate files.\nFreed {format_bytes(freed_bytes)} storage space."
            )
            self._start_scan()


# ----------------------------------------------------------------------
# 4. Operation History & Undo Page
# ----------------------------------------------------------------------

class HistoryPage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            "Operation History & Undo",
            "View past organization operations and instantly restore moved files with single-click Undo.",
            parent
        )
        self._init_content()

    def _init_content(self):
        ctrl_bar = QHBoxLayout()
        btn_refresh = QPushButton("🔄 Refresh Log")
        btn_refresh.setCursor(Qt.PointingHandCursor)
        btn_refresh.clicked.connect(self.load_history)

        btn_undo = QPushButton("↩️ Undo Last Operation")
        btn_undo.setObjectName("PrimaryButton")
        btn_undo.setCursor(Qt.PointingHandCursor)
        btn_undo.clicked.connect(self._undo_last)

        ctrl_bar.addWidget(btn_refresh)
        ctrl_bar.addStretch()
        ctrl_bar.addWidget(btn_undo)
        self.content_layout.addLayout(ctrl_bar)

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels([
            "ID", "Timestamp", "Operation", "Source Path", "Destination Path", "Status"
        ])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.content_layout.addWidget(self.history_table)

        self.load_history()

    def load_history(self):
        db = DatabaseManager()
        history = db.get_history(limit=100, include_undone=True)

        self.history_table.setRowCount(0)
        for item in history:
            row = self.history_table.rowCount()
            self.history_table.insertRow(row)

            is_undone = item.get("is_undone", 0) == 1
            status_text = "Restored (Undone)" if is_undone else "Active"

            self.history_table.setItem(row, 0, QTableWidgetItem(str(item["id"])))
            self.history_table.setItem(row, 1, QTableWidgetItem(item["timestamp"][:19].replace('T', ' ')))
            self.history_table.setItem(row, 2, QTableWidgetItem(item["operation_type"].upper()))
            self.history_table.setItem(row, 3, QTableWidgetItem(item["source_path"]))
            self.history_table.setItem(row, 4, QTableWidgetItem(item["dest_path"]))
            self.history_table.setItem(row, 5, QTableWidgetItem(status_text))

    def _undo_last(self):
        db = DatabaseManager()
        history = db.get_history(limit=1, include_undone=False)
        if not history:
            QMessageBox.information(self, "No History", "No active operations available to undo.")
            return

        last_op = history[0]
        op_id = last_op["id"]

        success = undo_operation(op_id)
        if success:
            QMessageBox.information(self, "Undo Success", f"↩️ Restored file: '{Path(last_op['source_path']).name}'")
            self.load_history()
        else:
            QMessageBox.warning(self, "Undo Failed", f"Failed to undo operation #{op_id}.")


# ----------------------------------------------------------------------
# 5. Analytics & Storage Statistics Page
# ----------------------------------------------------------------------

class StatisticsPage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            "Analytics & Storage Insights",
            "Visual breakdown of organized categories, common file types, and processed storage volume.",
            parent
        )
        self._init_content()

    def _init_content(self):
        self.stats_container = QVBoxLayout()
        self.content_layout.addLayout(self.stats_container)
        self.load_statistics()

    def load_statistics(self):
        # Clear existing widgets in stats container
        while self.stats_container.count():
            item = self.stats_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        db = DatabaseManager()
        stats = db.get_total_statistics()

        total_files = stats.get("total_organized", 0)
        total_bytes = stats.get("total_bytes", 0)
        cat_counts = stats.get("category_counts", {})

        # Overview Banner
        banner = QLabel(f"📈 Total Processed: <b>{total_files} files</b> ({format_bytes(total_bytes)})")
        banner.setStyleSheet("font-size: 16px; margin-bottom: 12px;")
        self.stats_container.addWidget(banner)

        if not cat_counts:
            lbl = QLabel("No file organization history recorded yet.")
            lbl.setObjectName("MutedText")
            self.stats_container.addWidget(lbl)
            return

        # Category Progress Bars
        for category, count in cat_counts.items():
            box = QVBoxLayout()
            pct = int((count / max(total_files, 1)) * 100)
            lbl = QLabel(f"<b>{category}</b>: {count} files ({pct}%)")
            pbar = QProgressBar()
            pbar.setValue(pct)
            pbar.setFixedHeight(12)
            pbar.setTextVisible(False)
            box.addWidget(lbl)
            box.addWidget(pbar)
            box.addSpacing(8)
            self.stats_container.addLayout(box)


# ----------------------------------------------------------------------
# 6. Settings Page
# ----------------------------------------------------------------------

class SettingsPage(BasePage):
    theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(
            "Application Settings",
            "Customize appearance, behavior, default paths, and background folder watchdog monitoring.",
            parent
        )
        self.settings_mgr = SettingsManager()
        self._init_content()

    def _init_content(self):
        layout = QVBoxLayout()

        # Options
        self.cb_theme = QComboBox()
        self.cb_theme.addItems(["Dark", "Light"])
        self.cb_theme.setCurrentText(self.settings_mgr.get("theme", "Dark"))

        self.chk_auto_monitor = QCheckBox("Enable Watchdog real-time folder monitoring on startup")
        self.chk_auto_monitor.setChecked(self.settings_mgr.get("auto_monitor", False))

        self.chk_notifications = QCheckBox("Show desktop notifications after auto-organizing")
        self.chk_notifications.setChecked(self.settings_mgr.get("notifications", True))

        self.chk_safe_overwrite = QCheckBox("Prevent file overwrites (automatically append (1), (2) to duplicate target filenames)")
        self.chk_safe_overwrite.setChecked(self.settings_mgr.get("safe_overwrite", True))

        self.chk_ignore_hidden = QCheckBox("Ignore system & hidden files (.DS_Store, thumbs.db, dotfiles)")
        self.chk_ignore_hidden.setChecked(self.settings_mgr.get("ignore_hidden", True))

        layout.addWidget(QLabel("Appearance Theme:"))
        layout.addWidget(self.cb_theme)
        layout.addSpacing(12)
        layout.addWidget(self.chk_auto_monitor)
        layout.addWidget(self.chk_notifications)
        layout.addWidget(self.chk_safe_overwrite)
        layout.addWidget(self.chk_ignore_hidden)
        layout.addSpacing(16)

        btn_save = QPushButton("💾 Save Preferences")
        btn_save.setObjectName("PrimaryButton")
        btn_save.setFixedWidth(160)
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.clicked.connect(self._save_settings)
        layout.addWidget(btn_save)

        self.content_layout.addLayout(layout)

    def _save_settings(self):
        new_theme = self.cb_theme.currentText()
        self.settings_mgr.set("theme", new_theme)
        self.settings_mgr.set("auto_monitor", self.chk_auto_monitor.isChecked())
        self.settings_mgr.set("notifications", self.chk_notifications.isChecked())
        self.settings_mgr.set("safe_overwrite", self.chk_safe_overwrite.isChecked())
        self.settings_mgr.set("ignore_hidden", self.chk_ignore_hidden.isChecked())

        self.theme_changed.emit(new_theme)
        QMessageBox.information(self, "Preferences Saved", "💾 Settings saved successfully.")


# ----------------------------------------------------------------------
# 7. About Page
# ----------------------------------------------------------------------

class AboutPage(BasePage):
    def __init__(self, parent=None):
        super().__init__(
            f"About {APP_NAME}",
            f"Version {APP_VERSION} | Built with Python & PySide6",
            parent
        )
        self._init_content()

    def _init_content(self):
        info_label = QLabel(
            f"<b>{APP_NAME}</b> is an offline, privacy-first desktop file organizer.<br><br>"
            f"<b>Author:</b> {APP_AUTHOR}<br>"
            f"<b>Engine:</b> PySide6 (Qt6) + Watchdog + RapidFuzz + SQLite<br>"
            f"<b>Architecture:</b> Modular Plugin System ready for AI Image Classification, OCR, and Tagging plugins.<br><br>"
            f"<i>All files are processed locally on your device with 100% data privacy.</i>"
        )
        info_label.setWordWrap(True)
        self.content_layout.addWidget(info_label)
