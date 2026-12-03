"""
Sortify v2.0.4 - File Read & Write Access Checker UI Page
PySide6 presentation page featuring non-destructive access inspection,
background QThread scanning, metric cards, status filter pills, results table,
inspector side panel, and report exporters.
"""

import json
import os
import csv
from pathlib import Path
from typing import List, Dict, Any, Optional

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QCheckBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QFileDialog, QMessageBox, QProgressBar, QAbstractItemView, QMenu,
    QSplitter, QTextEdit
)
from PySide6.QtCore import Qt, Signal, QThread, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QColor, QFont

from core.access.checker import AccessChecker
from core.access.models import AccessResult, AccessStatus, AccessSummary
from core.utils import format_bytes, logger


# ----------------------------------------------------------------------
# Background QThread Access Worker
# ----------------------------------------------------------------------

class AccessWorker(QThread):
    progress_signal = Signal(int, int, str, float)  # current, total, name, pct
    result_signal = Signal(object)                 # AccessResult
    finished_signal = Signal(object)               # AccessSummary

    def __init__(self, target_paths: List[str], is_folder: bool, follow_symlinks: bool = False):
        super().__init__()
        self.target_paths = target_paths
        self.is_folder = is_folder
        self.follow_symlinks = follow_symlinks
        self._is_cancelled = False
        self.checker = AccessChecker()

    def cancel(self):
        self._is_cancelled = True

    def is_cancelled(self) -> bool:
        return self._is_cancelled

    def run(self):
        def progress_cb(current, total, file_name, pct):
            self.progress_signal.emit(current, total, file_name, pct)

        if self.is_folder and len(self.target_paths) == 1:
            summary = self.checker.scan_folder(
                self.target_paths[0],
                follow_symlinks=self.follow_symlinks,
                cancel_check=self.is_cancelled,
                progress_callback=progress_cb
            )
        else:
            summary = self.checker.scan_file_list(
                self.target_paths,
                target_path="Selected File Batch" if len(self.target_paths) > 1 else (self.target_paths[0] if self.target_paths else "None"),
                cancel_check=self.is_cancelled,
                progress_callback=progress_cb
            )

        self.finished_signal.emit(summary)


# ----------------------------------------------------------------------
# Reusable Metric Card Widget
# ----------------------------------------------------------------------

class AccessStatCard(QFrame):
    """Reusable Summary Metric Card Component for Access Checker styled with Google One."""

    clicked = Signal()

    def __init__(self, title: str, value: str, icon: str, color: str = "#1a73e8", parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setCursor(Qt.PointingHandCursor)
        self.setStyleSheet("""
            QFrame {
                border-radius: 16px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        icon_label = QLabel(icon)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setFixedSize(36, 36)
        icon_label.setStyleSheet(f"""
            font-size: 18px;
            background-color: {color}1a;
            color: {color};
            border-radius: 10px;
            border: 1px solid {color}33;
        """)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)

        lbl_title = QLabel(title)
        lbl_title.setObjectName("MutedText")
        lbl_title.setStyleSheet("font-size: 11px; font-weight: 600;")

        self.lbl_val = QLabel(value)
        self.lbl_val.setObjectName("CardValue")
        self.lbl_val.setStyleSheet("font-size: 16px; font-weight: 800;")

        text_layout.addWidget(lbl_title)
        text_layout.addWidget(self.lbl_val)

        layout.addWidget(icon_label)
        layout.addLayout(text_layout)
        layout.addStretch()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def set_value(self, value: str):
        self.lbl_val.setText(value)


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
# File Access & Permissions View Page
# ----------------------------------------------------------------------

class AccessPage(BasePage):
    """File Read & Write Access Checker View Page (v2.0.4)."""

    def __init__(self, parent=None):
        super().__init__(
            "File Access & Permissions",
            "Check whether files and folders can be safely read or written.",
            parent
        )
        self.setAcceptDrops(True)
        self.selected_paths: List[str] = []
        self.is_folder_mode: bool = False
        self.current_summary: Optional[AccessSummary] = None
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

        self.chk_symlinks = QCheckBox("Follow symbolic links")
        self.chk_symlinks.setToolTip("If checked, traverses symbolic links into target directories.")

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
        top_bar.addWidget(self.chk_symlinks)
        top_bar.addWidget(self.btn_scan)
        top_bar.addWidget(self.btn_cancel)
        self.content_layout.addLayout(top_bar)

        # Progress Section
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(10)
        self.progress_bar.setVisible(False)
        self.content_layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("Ready. Select target files or folder to check read/write access permissions.")
        self.status_lbl.setObjectName("MutedText")
        self.content_layout.addWidget(self.status_lbl)

        # Summary Metric Cards Bar
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(10)

        self.card_read_write = AccessStatCard("Read / Write", "0 Files", "✏️", "#34a853")
        self.card_read_only = AccessStatCard("Read Only", "0 Files", "🔒", "#fbbc04")
        self.card_inaccessible = AccessStatCard("Inaccessible", "0 Files", "⚠️", "#ea4335")
        self.card_dir_writable = AccessStatCard("Dir Writable", "0 Dirs", "📁", "#1a73e8")

        self.card_read_write.clicked.connect(lambda: self._set_filter("read_write"))
        self.card_read_only.clicked.connect(lambda: self._set_filter("read_only"))
        self.card_inaccessible.clicked.connect(lambda: self._set_filter("inaccessible"))
        self.card_dir_writable.clicked.connect(lambda: self._set_filter("ALL"))

        cards_layout.addWidget(self.card_read_write)
        cards_layout.addWidget(self.card_read_only)
        cards_layout.addWidget(self.card_inaccessible)
        cards_layout.addWidget(self.card_dir_writable)
        self.content_layout.addLayout(cards_layout)

        self.content_layout.addSpacing(6)

        # Filter Pills Bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(6)

        self.btn_filter_all = QPushButton("All (0)")
        self.btn_filter_rw = QPushButton("✏️ Read/Write (0)")
        self.btn_filter_ro = QPushButton("🔒 Read Only (0)")
        self.btn_filter_readable = QPushButton("📖 Readable (0)")
        self.btn_filter_writable = QPushButton("🖊 Writable (0)")
        self.btn_filter_inaccessible = QPushButton("⚠️ Inaccessible (0)")
        self.btn_filter_unknown = QPushButton("❓ Unknown (0)")

        self.filter_buttons = {
            "ALL": self.btn_filter_all,
            "read_write": self.btn_filter_rw,
            "read_only": self.btn_filter_ro,
            "readable": self.btn_filter_readable,
            "writable": self.btn_filter_writable,
            "inaccessible": self.btn_filter_inaccessible,
            "unknown": self.btn_filter_unknown,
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
        self.search_box.setPlaceholderText("Filter access results by filename, status, or reason...")
        self.search_box.textChanged.connect(self._apply_table_filter)
        tbl_search_bar.addWidget(self.search_box)
        self.content_layout.addLayout(tbl_search_bar)

        # Main Splitter (Table + Inspector Panel)
        splitter = QSplitter(Qt.Horizontal)

        # Left: Results Table
        self.results_table = QTableWidget(0, 6)
        self.results_table.setHorizontalHeaderLabels(["File", "Read", "Write", "Dir Create", "Status", "Reason"])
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

        insp_title = QLabel("File Access Details")
        insp_title.setObjectName("SectionTitle")
        insp_layout.addWidget(insp_title)

        self.details_box = QTextEdit()
        self.details_box.setReadOnly(True)
        self.details_box.setPlaceholderText("Select a file row to inspect detailed access permissions.")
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
        files, _ = QFileDialog.getOpenFileNames(self, "Select Files for Access Verification")
        if files:
            self.selected_paths = files
            self.is_folder_mode = False
            self.target_input.setText(f"{len(files)} selected file(s)")

    def _select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder for Access Verification")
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
                QMessageBox.warning(self, "No Target", "Please select files or a folder to check access permissions.")
                return

        self.btn_scan.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_lbl.setText("Initializing access scan...")

        follow_symlinks = self.chk_symlinks.isChecked()
        self.worker = AccessWorker(self.selected_paths, self.is_folder_mode, follow_symlinks=follow_symlinks)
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
        self.status_lbl.setText(f"Checking access ({current}/{total} - {pct:.1f}%): {file_name}")

    def _on_scan_finished(self, summary: AccessSummary):
        self.current_summary = summary
        self.progress_bar.setVisible(False)
        self.btn_scan.setEnabled(True)
        self.btn_cancel.setEnabled(False)

        # Update Summary Stat Cards
        self.card_read_write.set_value(f"{summary.read_write_count} Files")
        self.card_read_only.set_value(f"{summary.read_only_count} Files")
        self.card_inaccessible.set_value(f"{summary.inaccessible_count} Files")
        dir_cnt = sum(1 for r in summary.results if r.directory_writable)
        self.card_dir_writable.set_value(f"{dir_cnt} Dirs")

        # Update Filter Buttons Count Labels
        self.btn_filter_all.setText(f"All ({summary.total_files})")
        self.btn_filter_rw.setText(f"✏️ Read/Write ({summary.read_write_count})")
        self.btn_filter_ro.setText(f"🔒 Read Only ({summary.read_only_count})")
        self.btn_filter_readable.setText(f"📖 Readable ({summary.readable_count})")
        self.btn_filter_writable.setText(f"🖊 Writable ({summary.writable_count})")
        self.btn_filter_inaccessible.setText(f"⚠️ Inaccessible ({summary.inaccessible_count})")
        self.btn_filter_unknown.setText(f"❓ Unknown ({summary.unknown_count})")

        self.status_lbl.setText(
            f"Access scan completed in {summary.duration:.2f}s: {summary.total_files} files checked "
            f"({summary.read_write_count} Read/Write, {summary.read_only_count} Read Only, "
            f"{summary.inaccessible_count} Inaccessible, {summary.unknown_count} Unknown)."
        )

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
                if key == "read_write":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #34a853; background-color: #e6f4ea; color: #34a853;")
                elif key == "read_only":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #fbbc04; background-color: #fef7e0; color: #b06000;")
                elif key == "inaccessible":
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #ea4335; background-color: #fce8e6; color: #ea4335;")
                else:
                    btn.setStyleSheet("font-weight: 700; border-radius: 16px; border: 1.5px solid #1a73e8; background-color: #e8f0fe; color: #1a73e8;")
            else:
                btn.setStyleSheet("border-radius: 16px;")

    def _populate_table(self):
        if not self.current_summary:
            return

        self.results_table.setSortingEnabled(False)
        self.results_table.setRowCount(0)

        # Priority Sort: Inaccessible first, then Read Only, then Unknown, then Read/Write
        STATUS_PRIORITY = {
            AccessStatus.INACCESSIBLE: 0,
            AccessStatus.UNKNOWN: 1,
            AccessStatus.READ_ONLY: 2,
            AccessStatus.READABLE: 3,
            AccessStatus.WRITABLE: 4,
            AccessStatus.READ_WRITE: 5,
        }

        sorted_results = sorted(
            self.current_summary.results,
            key=lambda r: (STATUS_PRIORITY.get(r.status, 9), r.file_name.lower())
        )

        for res in sorted_results:
            row = self.results_table.rowCount()
            self.results_table.insertRow(row)

            # Formatted badge strings & colors
            if res.status == AccessStatus.READ_WRITE:
                status_str = "✅ Read / Write"
                bg_color = "#10b98118"
                fg_color = "#10b981"
            elif res.status == AccessStatus.READ_ONLY:
                status_str = "🔒 Read Only"
                bg_color = "#f59e0b22"
                fg_color = "#f59e0b"
            elif res.status == AccessStatus.INACCESSIBLE:
                status_str = "⚠️ Inaccessible"
                bg_color = "#ef44442b"
                fg_color = "#ef4444"
            elif res.status == AccessStatus.WRITABLE:
                status_str = "🖊 Writable"
                bg_color = "#6366f120"
                fg_color = "#6366f1"
            elif res.status == AccessStatus.READABLE:
                status_str = "📖 Readable"
                bg_color = "#06b6d420"
                fg_color = "#06b6d4"
            else:
                status_str = "❓ Unknown"
                bg_color = "#71717a1a"
                fg_color = "#71717a"

            read_str = "✅ Yes" if res.readable else "❌ No"
            write_str = "✅ Yes" if res.writable else "❌ No"
            dir_str = "✅ Yes" if res.directory_writable else "❌ No"

            item_file = QTableWidgetItem(res.file_name)
            item_file.setData(Qt.UserRole, res)

            item_read = QTableWidgetItem(read_str)
            item_write = QTableWidgetItem(write_str)
            item_dir = QTableWidgetItem(dir_str)

            item_status = QTableWidgetItem(status_str)
            item_status.setBackground(QColor(bg_color))
            item_status.setForeground(QColor(fg_color))
            font = QFont()
            font.setPointSize(10)
            font.setBold(True)
            item_status.setFont(font)

            item_reason = QTableWidgetItem(res.reason or "—")

            self.results_table.setItem(row, 0, item_file)
            self.results_table.setItem(row, 1, item_read)
            self.results_table.setItem(row, 2, item_write)
            self.results_table.setItem(row, 3, item_dir)
            self.results_table.setItem(row, 4, item_status)
            self.results_table.setItem(row, 5, item_reason)

        self.results_table.setSortingEnabled(True)
        self._apply_table_filter()

        if self.results_table.rowCount() > 0:
            self.results_table.selectRow(0)

    def _apply_table_filter(self):
        query = self.search_box.text().strip().lower()

        for row in range(self.results_table.rowCount()):
            item_file = self.results_table.item(row, 0)
            item_status = self.results_table.item(row, 4)
            item_reason = self.results_table.item(row, 5)

            text_combined = f"{item_file.text()} {item_status.text()} {item_reason.text()}".lower()

            res: AccessResult = item_file.data(Qt.UserRole)
            matches_filter = True

            if self.active_filter == "read_write":
                matches_filter = (res.status == AccessStatus.READ_WRITE)
            elif self.active_filter == "read_only":
                matches_filter = (res.status == AccessStatus.READ_ONLY)
            elif self.active_filter == "readable":
                matches_filter = res.readable
            elif self.active_filter == "writable":
                matches_filter = res.writable
            elif self.active_filter == "inaccessible":
                matches_filter = (res.status == AccessStatus.INACCESSIBLE)
            elif self.active_filter == "unknown":
                matches_filter = (res.status == AccessStatus.UNKNOWN)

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

        res: AccessResult = item.data(Qt.UserRole)
        if not res:
            return

        read_badge = "✅ Yes" if res.readable else "❌ No"
        write_badge = "✅ Yes" if res.writable else "❌ No"
        dir_badge = "✅ Yes" if res.directory_writable else "❌ No"

        details_str = (
            f"<b>File Name:</b> {res.file_name}<br>"
            f"<b>Full Path:</b> {res.path}<br>"
            f"<b>File Size:</b> {format_bytes(res.file_size)} ({res.file_size:,} bytes)<br><br>"
            f"<b>Readable:</b> {read_badge}<br>"
            f"<b>Writable:</b> {write_badge}<br>"
            f"<b>Directory Writable (Create):</b> {dir_badge}<br><br>"
            f"<b>Access Status:</b> <b>{res.display_status}</b><br>"
            f"<b>Reason / Diagnostic:</b> {res.reason or 'None'}<br>"
            f"<b>Checked At:</b> {res.checked_at}<br>"
        )

        self.details_box.setHtml(details_str)

    def _show_context_menu(self, pos):
        item = self.results_table.itemAt(pos)
        if not item:
            return

        menu = QMenu(self)
        act_open = menu.addAction("📁 Open File Location")
        act_copy = menu.addAction("📋 Copy File Path")

        action = menu.exec_(self.results_table.mapToGlobal(pos))
        row = self.results_table.row(item)
        res: AccessResult = self.results_table.item(row, 0).data(Qt.UserRole)

        if action == act_open and res:
            QDesktopServices.openUrl(QUrl.fromLocalFile(res.path))
        elif action == act_copy and res:
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(res.path)

    def _open_file_location(self):
        row = self.results_table.currentRow()
        if row >= 0:
            item = self.results_table.item(row, 0)
            if item:
                res: AccessResult = item.data(Qt.UserRole)
                if res:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(res.path))

    # Export Helpers
    def _export_csv(self):
        if not self.current_summary:
            QMessageBox.information(self, "No Results", "No scan results available to export.")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Access Report (CSV)", "access_report.csv", "CSV Files (*.csv)")
        if file_path:
            with open(file_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(["File Name", "Path", "Size (Bytes)", "Readable", "Writable", "Directory Writable", "Status", "Reason", "Checked At"])
                for r in self.current_summary.results:
                    writer.writerow([
                        r.file_name, r.path, r.file_size,
                        "Yes" if r.readable else "No",
                        "Yes" if r.writable else "No",
                        "Yes" if r.directory_writable else "No",
                        r.status_value, r.reason, r.checked_at
                    ])
            QMessageBox.information(self, "Export Success", f"📥 Report saved successfully to:\n{file_path}")

    def _export_json(self):
        if not self.current_summary:
            QMessageBox.information(self, "No Results", "No scan results available to export.")
            return

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Access Report (JSON)", "access_report.json", "JSON Files (*.json)")
        if file_path:
            data = {
                "target_path": self.current_summary.target_path,
                "timestamp": self.current_summary.timestamp,
                "total_files": self.current_summary.total_files,
                "readable_count": self.current_summary.readable_count,
                "writable_count": self.current_summary.writable_count,
                "read_write_count": self.current_summary.read_write_count,
                "read_only_count": self.current_summary.read_only_count,
                "inaccessible_count": self.current_summary.inaccessible_count,
                "unknown_count": self.current_summary.unknown_count,
                "duration_seconds": self.current_summary.duration,
                "results": [
                    {
                        "file_name": r.file_name,
                        "path": r.path,
                        "file_size": r.file_size,
                        "readable": r.readable,
                        "writable": r.writable,
                        "directory_writable": r.directory_writable,
                        "status": r.status_value,
                        "reason": r.reason,
                        "checked_at": r.checked_at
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

        file_path, _ = QFileDialog.getSaveFileName(self, "Export Access Report (TXT)", "access_report.txt", "Text Files (*.txt)")
        if file_path:
            lines = [
                "============================================================",
                "       SORTIFY v2.0.4 FILE ACCESS CHECKER REPORT            ",
                "============================================================",
                f"Target Path:      {self.current_summary.target_path}",
                f"Timestamp:        {self.current_summary.timestamp}",
                f"Scan Duration:    {self.current_summary.duration:.2f} seconds",
                f"Total Files:      {self.current_summary.total_files}",
                f"Read / Write:     {self.current_summary.read_write_count}",
                f"Read Only:        {self.current_summary.read_only_count}",
                f"Inaccessible:     {self.current_summary.inaccessible_count}",
                f"Unknown:          {self.current_summary.unknown_count}",
                "============================================================",
                ""
            ]

            for idx, r in enumerate(self.current_summary.results, 1):
                lines.append(f"[{idx}] {r.file_name} - Status: {r.display_status} (Read: {'Yes' if r.readable else 'No'}, Write: {'Yes' if r.writable else 'No'}, Dir: {'Yes' if r.directory_writable else 'No'})")
                lines.append(f"    Path: {r.path}")
                lines.append(f"    Reason: {r.reason or 'N/A'}")
                lines.append("")

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(lines))
            QMessageBox.information(self, "Export Success", f"📥 Report saved successfully to:\n{file_path}")
