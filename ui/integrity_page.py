"""
Sortify - Advanced File & Folder Integrity Checker UI Page
PySide6 presentation page featuring drag & drop, background QThread scanning,
status filter pills, interactive result tables, inspector side panel, and report exporters.
"""

import json
import os
import csv
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QFileDialog, QMessageBox, QProgressBar, QAbstractItemView, QMenu,
    QSplitter, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QThread, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QColor, QFont

from core.integrity.engine import IntegrityEngine
from core.integrity.models import IntegrityResult, IntegrityStatus, ScanSummary, ValidationLevel
from core.utils import format_bytes, logger


# ----------------------------------------------------------------------
# Background QThread Integrity Worker
# ----------------------------------------------------------------------

class IntegrityWorker(QThread):
    progress_signal = Signal(int, int, str, float)  # current, total, name, pct
    result_signal = Signal(object)                 # IntegrityResult
    finished_signal = Signal(object)               # ScanSummary

    def __init__(self, target_paths: List[str], is_folder: bool, calculate_hash: bool = False):
        super().__init__()
        self.target_paths = target_paths
        self.is_folder = is_folder
        self.calculate_hash = calculate_hash
        self._is_cancelled = False
        self.engine = IntegrityEngine()

    def cancel(self):
        self._is_cancelled = True

    def is_cancelled(self) -> bool:
        return self._is_cancelled

    def run(self):
        def progress_cb(current, total, file_name, pct):
            self.progress_signal.emit(current, total, file_name, pct)

        if self.is_folder and len(self.target_paths) == 1:
            summary = self.engine.scan_folder(
                self.target_paths[0],
                calculate_hash=self.calculate_hash,
                cancel_check=self.is_cancelled,
                progress_callback=progress_cb
            )
        else:
            summary = self.engine.scan_file_list(
                self.target_paths,
                target_path="Selected File Batch" if len(self.target_paths) > 1 else (self.target_paths[0] if self.target_paths else "None"),
                calculate_hash=self.calculate_hash,
                cancel_check=self.is_cancelled,
                progress_callback=progress_cb
            )

        self.finished_signal.emit(summary)


# ----------------------------------------------------------------------
# Base Page Layout Container
# ----------------------------------------------------------------------

class BasePage(QWidget):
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
# Integrity Checker View Page
# ----------------------------------------------------------------------

class IntegrityPage(BasePage):
    """Advanced File & Folder Integrity Checker View."""

    def __init__(self, parent=None):
        super().__init__(
            "File & Folder Integrity Checker",
            "Check files and folders for corruption, readability, and format-specific integrity problems.",
            parent
        )
        self.setAcceptDrops(True)
        self.selected_paths: List[str] = []
        self.is_folder_mode: bool = False
        self.current_summary: Optional[ScanSummary] = None
        self.active_filter: str = "ALL"
        self._init_content()

    def _init_content(self):
        # Target Input & Action Bar
        top_bar = QHBoxLayout()
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("Select files, folder, or drag & drop here...")

        btn_files = QPushButton("📄 Select Files")
        btn_files.setCursor(Qt.PointingHandCursor)
        btn_files.clicked.connect(self._select_files)

        btn_folder = QPushButton("📁 Select Folder")
        btn_folder.setCursor(Qt.PointingHandCursor)
        btn_folder.clicked.connect(self._select_folder)

        self.chk_hash = QCheckBox("Calculate SHA-256 hash")
        self.chk_hash.setToolTip("Computes SHA-256 digest for reference (may slow down scan on large files).")

        self.btn_scan = QPushButton("🔍 Start Scan")
        self.btn_scan.setObjectName("PrimaryButton")
        self.btn_scan.setCursor(Qt.PointingHandCursor)
        self.btn_scan.clicked.connect(self._start_scan)

        self.btn_cancel = QPushButton("⏹ Cancel")
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_scan)

        top_bar.addWidget(self.target_input, 2)
        top_bar.addWidget(btn_files)
        top_bar.addWidget(btn_folder)
        top_bar.addWidget(self.chk_hash)
        top_bar.addWidget(self.btn_scan)
        top_bar.addWidget(self.btn_cancel)
        self.content_layout.addLayout(top_bar)

        # Progress Section
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setVisible(False)
        self.content_layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("Ready. Select target files or folder to perform integrity verification.")
        self.status_lbl.setObjectName("MutedText")
        self.content_layout.addWidget(self.status_lbl)

        self.content_layout.addSpacing(8)

        # Filter Pills Bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(6)

        self.btn_filter_all = QPushButton("All (0)")
        self.btn_filter_corrupted = QPushButton("❌ Corrupted (0)")
        self.btn_filter_warning = QPushButton("⚠️ Warning (0)")
        self.btn_filter_healthy = QPushButton("✅ Healthy (0)")
        self.btn_filter_unreadable = QPushButton("🔒 Unreadable (0)")
        self.btn_filter_unsupported = QPushButton("⚪ Unsupported (0)")
        self.btn_filter_empty = QPushButton("📄 Empty (0)")

        self.filter_buttons = {
            "ALL": self.btn_filter_all,
            "CORRUPTED": self.btn_filter_corrupted,
            "WARNING": self.btn_filter_warning,
            "HEALTHY": self.btn_filter_healthy,
            "UNREADABLE": self.btn_filter_unreadable,
            "UNSUPPORTED": self.btn_filter_unsupported,
            "EMPTY": self.btn_filter_empty,
        }

        for key, btn in self.filter_buttons.items():
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, k=key: self._set_filter(k))
            filter_bar.addWidget(btn)

        filter_bar.addStretch()
        self._update_filter_button_styles()
        self.content_layout.addLayout(filter_bar)

        # Quick Search Bar for Table
        tbl_search_bar = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter table results by name, format, or reason...")
        self.search_box.textChanged.connect(self._apply_table_filter)
        tbl_search_bar.addWidget(self.search_box)
        self.content_layout.addLayout(tbl_search_bar)

        # Main Splitter (Table + Inspector Panel)
        splitter = QSplitter(Qt.Horizontal)

        # Left: Results Table
        self.results_table = QTableWidget(0, 5)
        self.results_table.setHorizontalHeaderLabels(["File", "Format", "Size", "Status", "Reason"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.results_table.setSortingEnabled(True)
        self.results_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.results_table.customContextMenuRequested.connect(self._show_context_menu)
        self.results_table.itemSelectionChanged.connect(self._on_row_selected)
        self.results_table.doubleClicked.connect(self._open_file_location)
        splitter.addWidget(self.results_table)

        # Right: Inspector Panel
        inspector_frame = QFrame()
        inspector_frame.setProperty("class", "card")
        inspector_frame.setMinimumWidth(320)
        insp_layout = QVBoxLayout(inspector_frame)
        insp_layout.setContentsMargins(12, 12, 12, 12)

        insp_title = QLabel("Result Details")
        insp_title.setObjectName("SectionTitle")
        insp_layout.addWidget(insp_title)

        self.details_box = QTextEdit()
        self.details_box.setReadOnly(True)
        self.details_box.setPlaceholderText("Select a file row to inspect detailed verification parameters.")
        insp_layout.addWidget(self.details_box)

        splitter.addWidget(inspector_frame)
        splitter.setSizes([720, 380])
        self.content_layout.addWidget(splitter, 1)

        # Export Reports Bar
        exp_bar = QHBoxLayout()
        lbl_export = QLabel("Export Report:")
        lbl_export.setObjectName("MutedText")

        btn_csv = QPushButton("📥 Export CSV")
        btn_csv.setCursor(Qt.PointingHandCursor)
        btn_csv.clicked.connect(self._export_csv)

        btn_json = QPushButton("📥 Export JSON")
        btn_json.setCursor(Qt.PointingHandCursor)
        btn_json.clicked.connect(self._export_json)

        btn_txt = QPushButton("📥 Export TXT")
        btn_txt.setCursor(Qt.PointingHandCursor)
        btn_txt.clicked.connect(self._export_txt)

        exp_bar.addWidget(lbl_export)
        exp_bar.addWidget(btn_csv)
        exp_bar.addWidget(btn_json)
        exp_bar.addWidget(btn_txt)
        exp_bar.addStretch()
        self.content_layout.addLayout(exp_bar)

    # Drag & Drop Handlers
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if not urls:
            return

        paths = [u.toLocalFile() for u in urls if u.toLocalFile()]
        if len(paths) == 1 and os.path.isdir(paths[0]):
            self.selected_paths = [paths[0]]
            self.is_folder_mode = True
            self.target_input.setText(paths[0])
        else:
            self.selected_paths = paths
            self.is_folder_mode = False
            self.target_input.setText(f"{len(paths)} selected file(s)")

        self._start_scan()

    def _select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Select Files for Integrity Verification")
        if files:
            self.selected_paths = files
            self.is_folder_mode = False
            self.target_input.setText(f"{len(files)} selected file(s)")

    def _select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder for Integrity Verification")
        if folder:
            self.selected_paths = [folder]
            self.is_folder_mode = True
            self.target_input.setText(folder)

    def _start_scan(self):
        if not self.selected_paths:
            target_text = self.target_input.text().strip()
            if target_text and os.path.exists(target_text):
                if os.path.isdir(target_text):
                    self.selected_paths = [target_text]
                    self.is_folder_mode = True
                else:
                    self.selected_paths = [target_text]
                    self.is_folder_mode = False
            else:
                QMessageBox.warning(self, "No Target", "Please select files or a folder to perform integrity verification.")
                return

        self.btn_scan.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Initializing integrity scan...")

        calculate_hash = self.chk_hash.isChecked()
        self.worker = IntegrityWorker(self.selected_paths, self.is_folder_mode, calculate_hash=calculate_hash)
        self.worker.progress_signal.connect(self._on_scan_progress)
        self.worker.finished_signal.connect(self._on_scan_finished)
        self.worker.start()

    def _cancel_scan(self):
        if hasattr(self, 'worker') and self.worker.isRunning():
            self.worker.cancel()
            self.status_lbl.setText("Cancelling scan safely...")
            self.btn_cancel.setEnabled(False)

    def _on_scan_progress(self, current: int, total: int, file_name: str, pct: float):
        self.progress_bar.setValue(int(pct))
        self.status_lbl.setText(f"Scanning ({current}/{total} - {pct:.1f}%): {file_name}")

    def _on_scan_finished(self, summary: ScanSummary):
        self.current_summary = summary
        self.progress_bar.setVisible(False)
        self.btn_scan.setEnabled(True)
        self.btn_cancel.setEnabled(False)

        # Update Filter Buttons Count Labels
        self.btn_filter_all.setText(f"All ({summary.total_files})")
        self.btn_filter_corrupted.setText(f"❌ Corrupted ({summary.corrupted_count})")
        self.btn_filter_warning.setText(f"⚠️ Warning ({summary.warning_count})")
        self.btn_filter_healthy.setText(f"✅ Healthy ({summary.healthy_count})")
        self.btn_filter_unreadable.setText(f"🔒 Unreadable ({summary.unreadable_count})")
        self.btn_filter_unsupported.setText(f"⚪ Unsupported ({summary.unsupported_count})")
        self.btn_filter_empty.setText(f"📄 Empty ({getattr(summary, 'empty_count', 0)})")

        self.status_lbl.setText(
            f"Scan completed in {summary.duration:.2f}s: {summary.total_files} files scanned "
            f"({summary.healthy_count} healthy, {summary.warning_count} warning, {summary.corrupted_count} corrupted, "
            f"{summary.unreadable_count} unreadable, {summary.unsupported_count} unsupported, {getattr(summary, 'empty_count', 0)} empty)."
        )

        # If corrupted or warning files are found, automatically highlight corrupted/warning tab
        self._populate_table()

    def _set_filter(self, filter_key: str):
        self.active_filter = filter_key
        self._update_filter_button_styles()
        self._apply_table_filter()

    def _update_filter_button_styles(self):
        for key, btn in self.filter_buttons.items():
            is_active = (key == self.active_filter)
            btn.setChecked(is_active)
            if is_active:
                if key == "CORRUPTED":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #ea4335; background-color: #fce8e6; color: #ea4335;")
                elif key == "WARNING":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #fbbc04; background-color: #fef7e0; color: #b06000;")
                elif key == "HEALTHY":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #34a853; background-color: #e6f4ea; color: #34a853;")
                else:
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #1a73e8; background-color: #e8f0fe; color: #1a73e8;")
            else:
                btn.setStyleSheet("border-radius: 16px;")

    def _populate_table(self):
        if not self.current_summary:
            return

        self.results_table.setSortingEnabled(False)
        self.results_table.setRowCount(0)

        # Priority Sort: Corrupted first, then Warning, then Unreadable, then Unsupported, then Healthy, then Empty
        STATUS_PRIORITY = {
            IntegrityStatus.CORRUPTED: 0,
            IntegrityStatus.WARNING: 1,
            IntegrityStatus.UNREADABLE: 2,
            IntegrityStatus.UNSUPPORTED: 3,
            IntegrityStatus.HEALTHY: 4,
            IntegrityStatus.EMPTY: 5,
        }

        sorted_results = sorted(
            self.current_summary.results,
            key=lambda r: (STATUS_PRIORITY.get(r.status, 9), r.file_name.lower())
        )

        for res in sorted_results:
            row = self.results_table.rowCount()
            self.results_table.insertRow(row)

            # Formatted status string with badge icons & color styling
            if res.status == IntegrityStatus.HEALTHY:
                status_str = "✅ Healthy"
                bg_color = "#10b98118"
                fg_color = "#10b981"
            elif res.status == IntegrityStatus.WARNING:
                status_str = "⚠️ Warning"
                bg_color = "#f59e0b22"
                fg_color = "#f59e0b"
            elif res.status == IntegrityStatus.CORRUPTED:
                status_str = "❌ Corrupted"
                bg_color = "#ef44442b"
                fg_color = "#ef4444"
            elif res.status == IntegrityStatus.UNREADABLE:
                status_str = "🔒 Unreadable"
                bg_color = "#06b6d420"
                fg_color = "#06b6d4"
            elif res.status == IntegrityStatus.EMPTY:
                status_str = "📄 Empty"
                bg_color = "#94a3b81a"
                fg_color = "#94a3b8"
            else:
                status_str = "⚪ Unsupported"
                bg_color = "#71717a1a"
                fg_color = "#71717a"

            item_file = QTableWidgetItem(res.file_name)
            item_file.setData(Qt.UserRole, res)  # Attach full result object

            item_format = QTableWidgetItem(getattr(res, 'detected_format', res.file_type))
            item_size = QTableWidgetItem(format_bytes(res.file_size))

            item_status = QTableWidgetItem(status_str)
            item_status.setBackground(QColor(bg_color))
            item_status.setForeground(QColor(fg_color))
            font = QFont()
            font.setPointSize(10)
            font.setBold(True)
            item_status.setFont(font)

            item_reason = QTableWidgetItem(res.reason or "—")

            self.results_table.setItem(row, 0, item_file)
            self.results_table.setItem(row, 1, item_format)
            self.results_table.setItem(row, 2, item_size)
            self.results_table.setItem(row, 3, item_status)
            self.results_table.setItem(row, 4, item_reason)

        self.results_table.setSortingEnabled(True)
        self._apply_table_filter()

        # Select first visible row if present
        if self.results_table.rowCount() > 0:
            self.results_table.selectRow(0)

    def _apply_table_filter(self):
        query = self.search_box.text().strip().lower()

        for row in range(self.results_table.rowCount()):
            item_file = self.results_table.item(row, 0)
            item_type = self.results_table.item(row, 1)
            item_status = self.results_table.item(row, 3)
            item_reason = self.results_table.item(row, 4)

            text_combined = f"{item_file.text()} {item_type.text()} {item_status.text()} {item_reason.text()}".lower()

            res = item_file.data(Qt.UserRole)
            matches_filter = (self.active_filter == "ALL" or (res and res.status_value == self.active_filter))
            matches_query = (not query or query in text_combined)

            self.results_table.setRowHidden(row, not (matches_filter and matches_query))

    def _on_row_selected(self):
        selected_rows = self.results_table.selectedItems()
        if not selected_rows:
            self.details_box.clear()
            return

        item = self.results_table.item(self.results_table.currentRow(), 0)
        if not item:
            return

        res: IntegrityResult = item.data(Qt.UserRole)
        if not res:
            return

        details_str = (
            f"<b>File Name:</b> {res.file_name}<br>"
            f"<b>Full Path:</b> {res.file_path}<br>"
            f"<b>File Size:</b> {format_bytes(res.file_size)} ({res.file_size:,} bytes)<br>"
            f"<b>Detected Format:</b> {getattr(res, 'detected_format', res.file_type)}<br>"
            f"<b>MIME Type:</b> {getattr(res, 'mime_type', 'N/A')}<br>"
            f"<b>Status:</b> <b>{res.status_value}</b><br>"
            f"<b>Validation Level:</b> {getattr(res, 'level_value', 'BASIC')}<br>"
            f"<b>Confidence Score:</b> {getattr(res, 'confidence', 0.5):.2f}<br>"
            f"<b>Validator:</b> {res.validator_name}<br>"
            f"<b>Scan Duration:</b> {res.scan_duration:.3f} seconds<br>"
            f"<b>Reason:</b> {res.reason or 'None'}<br>"
        )

        if getattr(res, 'warnings', []):
            details_str += "<br><b>Warnings:</b><br>"
            for w in res.warnings:
                details_str += f"⚠️ {w}<br>"

        if res.sha256_hash:
            details_str += f"<br><b>SHA-256 Hash:</b><br><code>{res.sha256_hash}</code><br>"

        if res.details:
            details_str += "<br><b>Format Parameters:</b><br>"
            for k, v in res.details.items():
                details_str += f"&bull; <i>{k}:</i> {v}<br>"

        self.details_box.setHtml(details_str)

    def _show_context_menu(self, pos):
        item = self.results_table.itemAt(pos)
        if not item:
            return

        menu = QMenu(self)
        act_open = menu.addAction("📁 Open File Location")
        act_copy = menu.addAction("📋 Copy File Path")
        act_copy_hash = menu.addAction("🔑 Copy SHA-256 Hash")

        action = menu.exec_(self.results_table.mapToGlobal(pos))
        row = self.results_table.row(item)
        res: IntegrityResult = self.results_table.item(row, 0).data(Qt.UserRole)

        if action == act_open and res:
            QDesktopServices.openUrl(QUrl.fromLocalFile(res.file_path))
        elif action == act_copy and res:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(res.file_path)
        elif action == act_copy_hash and res:
            from PySide6.QtWidgets import QApplication
            if res.sha256_hash:
                QApplication.clipboard().setText(res.sha256_hash)

    def _open_file_location(self):
        row = self.results_table.currentRow()
        if row >= 0:
            item = self.results_table.item(row, 0)
            if item:
                res: IntegrityResult = item.data(Qt.UserRole)
                if res:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(res.file_path))

    # Export Helpers
    def _export_csv(self):
        if not self.current_summary:
            QMessageBox.information(self, "No Results", "No scan results available to export.")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Integrity Report (CSV)", "integrity_report.csv", "CSV Files (*.csv)")
        if file_path:
            with open(file_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["File Name", "Path", "Detected Format", "MIME Type", "Size (Bytes)", "Status", "Validation Level", "Confidence", "Validator", "Reason", "SHA256 Hash"])
                for r in self.current_summary.results:
                    writer.writerow([
                        r.file_name, r.file_path, getattr(r, 'detected_format', r.file_type),
                        getattr(r, 'mime_type', ''), r.file_size, r.status_value,
                        getattr(r, 'level_value', 'BASIC'), getattr(r, 'confidence', 0.5),
                        r.validator_name, r.reason, r.sha256_hash or ""
                    ])
            QMessageBox.information(self, "Export Success", f"📥 Report saved successfully to:\n{file_path}")

    def _export_json(self):
        if not self.current_summary:
            QMessageBox.information(self, "No Results", "No scan results available to export.")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Integrity Report (JSON)", "integrity_report.json", "JSON Files (*.json)")
        if file_path:
            data = {
                "target_path": self.current_summary.target_path,
                "timestamp": self.current_summary.timestamp,
                "total_files": self.current_summary.total_files,
                "healthy_count": self.current_summary.healthy_count,
                "warning_count": self.current_summary.warning_count,
                "corrupted_count": self.current_summary.corrupted_count,
                "unreadable_count": self.current_summary.unreadable_count,
                "unsupported_count": self.current_summary.unsupported_count,
                "empty_count": getattr(self.current_summary, 'empty_count', 0),
                "duration_seconds": self.current_summary.duration,
                "results": [
                    {
                        "file_name": r.file_name,
                        "file_path": r.file_path,
                        "file_size": r.file_size,
                        "file_type": r.file_type,
                        "detected_format": getattr(r, 'detected_format', r.file_type),
                        "mime_type": getattr(r, 'mime_type', ''),
                        "status": r.status_value,
                        "validation_level": getattr(r, 'level_value', 'BASIC'),
                        "confidence": getattr(r, 'confidence', 0.5),
                        "validator": r.validator_name,
                        "reason": r.reason,
                        "warnings": getattr(r, 'warnings', []),
                        "sha256_hash": r.sha256_hash,
                        "details": r.details
                    }
                    for r in self.current_summary.results
                ]
            }
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
            QMessageBox.information(self, "Export Success", f"📥 Report saved successfully to:\n{file_path}")

    def _export_txt(self):
        if not self.current_summary:
            QMessageBox.information(self, "No Results", "No scan results available to export.")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Integrity Report (TXT)", "integrity_report.txt", "Text Files (*.txt)")
        if file_path:
            lines = [
                "============================================================",
                "       SORTIFY ADVANCED INTEGRITY CHECKER REPORT            ",
                "============================================================",
                f"Target Path:    {self.current_summary.target_path}",
                f"Timestamp:      {self.current_summary.timestamp}",
                f"Scan Duration:  {self.current_summary.duration:.2f} seconds",
                f"Total Files:    {self.current_summary.total_files}",
                f"Healthy:        {self.current_summary.healthy_count}",
                f"Warnings:       {self.current_summary.warning_count}",
                f"Corrupted:      {self.current_summary.corrupted_count}",
                f"Unreadable:     {self.current_summary.unreadable_count}",
                f"Unsupported:    {self.current_summary.unsupported_count}",
                f"Empty:          {getattr(self.current_summary, 'empty_count', 0)}",
                "============================================================",
                ""
            ]

            for idx, r in enumerate(self.current_summary.results, 1):
                fmt = getattr(r, 'detected_format', r.file_type)
                lines.append(f"[{idx}] {r.file_name} ({fmt}) - Status: {r.status_value} [Level: {getattr(r, 'level_value', 'BASIC')}]")
                lines.append(f"    Path: {r.file_path}")
                lines.append(f"    Reason: {r.reason or 'N/A'}")
                if getattr(r, 'warnings', []):
                    lines.append(f"    Warnings: {', '.join(r.warnings)}")
                if r.sha256_hash:
                    lines.append(f"    SHA256: {r.sha256_hash}")
                lines.append("")

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(lines))
            QMessageBox.information(self, "Export Success", f"📥 Report saved successfully to:\n{file_path}")
