"""
Sortify - Theme Engine & QSS Stylesheets (Windows 11 Fluent Design)
"""

from config import DARK_PALETTE, LIGHT_PALETTE

class ThemeEngine:
    """Generates PySide6 QSS stylesheets for Dark and Light modes."""

    @staticmethod
    def get_stylesheet(mode: str = "Dark") -> str:
        p = DARK_PALETTE if mode.lower() == "dark" else LIGHT_PALETTE

        return f"""
        /* Global Reset & Base Styles */
        QWidget {{
            background-color: {p["bg_main"]};
            color: {p["text_main"]};
            font-family: 'Segoe UI', 'Inter', -apple-system, sans-serif;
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

        /* Cards & Container Panes */
        QFrame[class="card"] {{
            background-color: {p["bg_card"]};
            border: 1px solid {p["border"]};
            border-radius: 12px;
            padding: 16px;
        }}
        QFrame[class="card"]:hover {{
            border: 1px solid {p["accent"]};
        }}

        /* Sidebar Styling */
        QFrame#SidebarFrame {{
            background-color: {p["bg_sidebar"]};
            border-right: 1px solid {p["border"]};
        }}

        QPushButton#NavButton {{
            background-color: transparent;
            color: {p["text_muted"]};
            border: none;
            border-radius: 8px;
            padding: 10px 16px;
            text-align: left;
            font-weight: 500;
            font-size: 13px;
        }}
        QPushButton#NavButton:hover {{
            background-color: {p["bg_card_hover"]};
            color: {p["text_main"]};
        }}
        QPushButton#NavButton[active="true"] {{
            background-color: {p["accent"]};
            color: #ffffff;
            font-weight: 600;
        }}

        /* Header Toolbar */
        QFrame#HeaderToolbar {{
            background-color: {p["bg_sidebar"]};
            border-bottom: 1px solid {p["border"]};
            padding: 8px 16px;
        }}

        /* Push Buttons */
        QPushButton {{
            background-color: {p["bg_card"]};
            color: {p["text_main"]};
            border: 1px solid {p["border"]};
            border-radius: 8px;
            padding: 8px 16px;
            font-weight: 500;
        }}
        QPushButton:hover {{
            background-color: {p["bg_card_hover"]};
            border-color: {p["text_dim"]};
        }}
        QPushButton:pressed {{
            background-color: {p["border"]};
        }}

        QPushButton#PrimaryButton {{
            background: {p["accent_gradient"]};
            color: #ffffff;
            border: none;
            font-weight: 600;
            padding: 10px 20px;
            border-radius: 8px;
        }}
        QPushButton#PrimaryButton:hover {{
            opacity: 0.9;
        }}

        /* LineEdit Inputs */
        QLineEdit {{
            background-color: {p["bg_input"]};
            color: {p["text_main"]};
            border: 1px solid {p["border"]};
            border-radius: 8px;
            padding: 8px 12px;
        }}
        QLineEdit:focus {{
            border: 2px solid {p["accent"]};
        }}

        /* Labels */
        QLabel#HeaderTitle {{
            font-size: 20px;
            font-weight: 700;
            color: {p["text_main"]};
        }}
        QLabel#SectionTitle {{
            font-size: 15px;
            font-weight: 600;
            color: {p["text_main"]};
        }}
        QLabel#MutedText {{
            color: {p["text_muted"]};
            font-size: 12px;
        }}
        QLabel#CardValue {{
            font-size: 24px;
            font-weight: 700;
            color: {p["text_main"]};
        }}

        /* Status Bar */
        QStatusBar {{
            background-color: {p["bg_sidebar"]};
            color: {p["text_muted"]};
            border-top: 1px solid {p["border"]};
        }}

        /* Table & Lists */
        QTableWidget, QListWidget {{
            background-color: {p["bg_card"]};
            border: 1px solid {p["border"]};
            border-radius: 8px;
            gridline-color: {p["border_subtle"]};
        }}
        QHeaderView::section {{
            background-color: {p["bg_sidebar"]};
            color: {p["text_muted"]};
            padding: 8px;
            border: none;
            border-bottom: 1px solid {p["border"]};
            font-weight: 600;
        }}
        """
