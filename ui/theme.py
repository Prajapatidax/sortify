"""
Sortify - Theme Engine & QSS Stylesheets (Google One / Material 3 Design System)
"""

from config import DARK_PALETTE, LIGHT_PALETTE

class ThemeEngine:
    """Generates PySide6 QSS stylesheets for Dark and Light modes based on Google One design."""

    @staticmethod
    def get_stylesheet(mode: str = "Dark") -> str:
        p = DARK_PALETTE if mode.lower() == "dark" else LIGHT_PALETTE

        return f"""
        /* Global Reset & Base Styles */
        QWidget {{
            background-color: {p["bg_main"]};
            color: {p["text_main"]};
            font-family: 'Inter', 'Segoe UI', -apple-system, sans-serif;
            font-size: 13px;
            selection-background-color: {p["accent"]};
            selection-color: #ffffff;
        }}

        /* Main Window */
        QMainWindow {{
            background-color: {p["bg_main"]};
        }}

        /* Scrollbars */
        QScrollBar:vertical {{
            border: none;
            background: transparent;
            width: 8px;
            margin: 0px;
        }}
        QScrollBar::handle:vertical {{
            background: {p["border"]};
            min-height: 24px;
            border-radius: 4px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {p["text_dim"]};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}

        /* Cards & Container Panes (Google One Rounded Cards) */
        QFrame[class="card"] {{
            background-color: {p["bg_card"]};
            border: 1px solid {p["border"]};
            border-radius: 16px;
            padding: 18px;
        }}
        QFrame[class="card"]:hover {{
            border: 1px solid {p["accent"]};
        }}

        /* Sidebar Styling (Google Drive / Workspace Pill Navigation) */
        QFrame#SidebarFrame {{
            background-color: {p["bg_sidebar"]};
            border-right: 1px solid {p["border"]};
        }}

        QPushButton#NavButton {{
            background-color: transparent;
            color: {p["text_muted"]};
            border: 1px solid transparent;
            border-radius: 18px;
            padding: 10px 18px;
            text-align: left;
            font-weight: 600;
            font-size: 13px;
        }}
        QPushButton#NavButton:hover {{
            background-color: {p["bg_card_hover"]};
            color: {p["text_main"]};
        }}
        QPushButton#NavButton[active="true"], QPushButton#NavButton:checked {{
            background-color: {p["sidebar_active"]};
            color: {p["accent"]};
            font-weight: 700;
            border: 1px solid {p["accent"]}33;
        }}

        /* Header Toolbar */
        QFrame#HeaderToolbar {{
            background-color: {p["bg_sidebar"]};
            border-bottom: 1px solid {p["border"]};
            padding: 10px 20px;
        }}

        /* Push Buttons (Google Pill Styling) */
        QPushButton {{
            background-color: {p["bg_card"]};
            color: {p["text_main"]};
            border: 1px solid {p["border"]};
            border-radius: 18px;
            padding: 8px 20px;
            font-weight: 600;
            font-size: 13px;
        }}
        QPushButton:hover {{
            background-color: {p["bg_card_hover"]};
            border-color: {p["accent"]};
            color: {p["accent"]};
        }}
        QPushButton:pressed {{
            background-color: {p["border_subtle"]};
        }}

        QPushButton#PrimaryButton {{
            background-color: {p["accent"]};
            color: #ffffff;
            border: none;
            font-weight: 700;
            padding: 9px 24px;
            border-radius: 18px;
        }}
        QPushButton#PrimaryButton:hover {{
            background-color: {p["accent_hover"]};
        }}

        /* LineEdit Inputs (Google Drive Pill Search & Inputs) */
        QLineEdit {{
            background-color: {p["bg_input"]};
            color: {p["text_main"]};
            border: 1px solid {p["border"]};
            border-radius: 18px;
            padding: 8px 16px;
            font-size: 13px;
        }}
        QLineEdit:focus {{
            border: 2px solid {p["accent"]};
            background-color: {p["bg_card"]};
        }}

        /* ComboBox */
        QComboBox {{
            background-color: {p["bg_input"]};
            color: {p["text_main"]};
            border: 1px solid {p["border"]};
            border-radius: 14px;
            padding: 6px 14px;
            font-size: 13px;
        }}
        QComboBox:focus {{
            border: 2px solid {p["accent"]};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}

        /* Labels */
        QLabel#HeaderTitle {{
            font-size: 20px;
            font-weight: 800;
            color: {p["text_main"]};
            letter-spacing: -0.3px;
        }}
        QLabel#SectionTitle {{
            font-size: 15px;
            font-weight: 700;
            color: {p["text_main"]};
        }}
        QLabel#MutedText {{
            color: {p["text_muted"]};
            font-size: 12px;
        }}
        QLabel#CardValue {{
            font-size: 24px;
            font-weight: 800;
            color: {p["text_main"]};
        }}

        /* Progress Bar (Google One Rounded Progress) */
        QProgressBar {{
            border: none;
            border-radius: 5px;
            background-color: {p["border_subtle"]};
            text-align: center;
            height: 10px;
            font-size: 10px;
            color: {p["text_main"]};
        }}
        QProgressBar::chunk {{
            background-color: {p["accent"]};
            border-radius: 5px;
        }}

        /* Status Bar */
        QStatusBar {{
            background-color: {p["bg_sidebar"]};
            color: {p["text_muted"]};
            border-top: 1px solid {p["border"]};
            padding: 4px 12px;
        }}

        /* Table & Lists (Google Drive Clean Table Style) */
        QTableWidget, QListWidget {{
            background-color: {p["bg_card"]};
            border: 1px solid {p["border"]};
            border-radius: 16px;
            gridline-color: {p["border_subtle"]};
            selection-background-color: {p["sidebar_active"]};
            selection-color: {p["accent"]};
            padding: 4px;
        }}
        QHeaderView::section {{
            background-color: {p["bg_main"]};
            color: {p["text_muted"]};
            padding: 10px 14px;
            border: none;
            border-bottom: 1px solid {p["border"]};
            font-weight: 700;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        """
