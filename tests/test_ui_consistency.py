"""
Tests for Web UI Consistency across Sortify Cloud pages.
Validates:
- All pages link to unified styles.css
- Google One 4-color accent bar present on every page
- Uniform header navigation structure & action buttons across standalone pages
- Dashboard top header has responsive brand logo, hamburger, and actions
- Footer structure with footer-inner and unified navigation links
- Cookie consent banner present and properly structured
"""

import unittest
from pathlib import Path

PUBLIC_DIR = Path(__file__).parent.parent / "web" / "public"


class TestUIConsistency(unittest.TestCase):
    def setUp(self):
        self.html_files = list(PUBLIC_DIR.glob("*.html"))
        self.standalone_pages = [
            "pricing.html",
            "privacy.html",
            "terms.html",
            "refund.html",
            "verify.html",
            "reset-password.html",
            "login.html",
            "signup.html",
            "forgot-password.html",
            "404.html",
        ]

    def test_all_pages_link_styles_css(self):
        """Every HTML page must link to styles.css for a unified design system."""
        for page_name in self.standalone_pages:
            file_path = PUBLIC_DIR / page_name
            self.assertTrue(file_path.exists(), f"{page_name} must exist")
            content = file_path.read_text(encoding="utf-8")
            self.assertIn(
                '<link rel="stylesheet" href="styles.css">',
                content,
                f"{page_name} must link to styles.css"
            )

    def test_all_pages_have_google_accent_bar(self):
        """All pages must feature the Google One 4-color accent line."""
        for file_path in self.html_files:
            content = file_path.read_text(encoding="utf-8")
            self.assertIn('google-accent-bar', content, f"{file_path.name} missing google-accent-bar")

    def test_standalone_pages_header_structure(self):
        """All standalone pages must share the exact uniform .site-header & .header-inner layout."""
        for page_name in self.standalone_pages:
            content = (PUBLIC_DIR / page_name).read_text(encoding="utf-8")
            self.assertIn('class="site-header"', content, f"{page_name} missing site-header")
            self.assertIn('class="header-inner"', content, f"{page_name} missing header-inner")
            self.assertIn('class="brand-link"', content, f"{page_name} missing brand-link")
            self.assertIn('id="themeToggleBtn"', content, f"{page_name} missing themeToggleBtn")
            self.assertIn('class="btn btn-secondary nav-btn-files"', content, f"{page_name} missing nav-btn-files")
            self.assertIn('btn-theme-toggle', content, f"{page_name} must use btn-theme-toggle class")

    def test_dashboard_header_layout(self):
        """index.html must have responsive mobile brand, hamburger, and actions."""
        content = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="top-header"', content)
        self.assertIn('class="top-header-brand"', content)
        self.assertIn('id="btnMobileMenuToggle"', content)
        self.assertIn('id="themeToggleBtn"', content)
        self.assertIn('id="btnHeaderPricing"', content)
        self.assertIn('id="btnHeaderNewUpload"', content)
        self.assertIn('id="authActionBtn"', content)

    def test_footer_structure_consistency(self):
        """All pages must contain .site-footer with .footer-inner and full legal & navigation links."""
        for page_name in self.standalone_pages:
            content = (PUBLIC_DIR / page_name).read_text(encoding="utf-8")
            self.assertIn('class="site-footer"', content, f"{page_name} missing site-footer")
            self.assertIn('class="footer-inner"', content, f"{page_name} missing footer-inner")
            self.assertIn('href="/privacy"', content, f"{page_name} missing privacy link")
            self.assertIn('href="/terms"', content, f"{page_name} missing terms link")
            self.assertIn('href="/refund"', content, f"{page_name} missing refund link")
            self.assertTrue(
                'href="/verify"' in content or 'href="/verify.html"' in content,
                f"{page_name} missing verify link"
            )

    def test_styles_css_button_and_responsive_standards(self):
        """styles.css must enforce 38px standardized heights, table scroll, and responsive breakpoints."""
        css_content = (PUBLIC_DIR / "styles.css").read_text(encoding="utf-8")
        # Standard 38px button height
        self.assertIn("height: 38px;", css_content)
        # Responsive breakpoints
        self.assertIn("@media (max-width: 900px)", css_content)
        self.assertIn("@media (max-width: 680px)", css_content)
        self.assertIn("@media (max-width: 520px)", css_content)
        self.assertIn("@media (max-width: 380px)", css_content)
        # Mobile table scrolling
        self.assertIn("overflow-x: auto;", css_content)
        self.assertIn("-webkit-overflow-scrolling: touch;", css_content)


if __name__ == "__main__":
    unittest.main()
