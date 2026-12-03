"""Regression checks for the landing navigation's normal-flow layout."""

import re
import unittest
from pathlib import Path


STYLESHEET = Path(__file__).resolve().parents[1] / "frontend" / "styles.css"


class NavbarLayoutTests(unittest.TestCase):
    def test_main_content_clears_the_streamlit_toolbar(self):
        css = STYLESHEET.read_text(encoding="utf-8")

        self.assertRegex(css, r"--sl-streamlit-header-height\s*:\s*3\.75rem")
        self.assertRegex(css, r"--sl-content-top-offset\s*:\s*calc\([^;]*\)")
        self.assertRegex(css, r"\[data-testid=\"stMainBlockContainer\"\]\s*\{[^}]*padding-top\s*:\s*var\(--sl-content-top-offset\)")
        self.assertNotRegex(css, r"#stMain\s*\{[^}]*height\s*:\s*100vh")
        self.assertNotRegex(css, r"#stMain\s*\{[^}]*overflow-y\s*:\s*auto")

    def test_auth_uses_the_shared_main_content_offset(self):
        project_dir = STYLESHEET.parent.parent
        auth_source = (project_dir / "frontend" / "auth.py").read_text(encoding="utf-8")
        css = STYLESHEET.read_text(encoding="utf-8")

        self.assertNotIn("sl-auth-view-inset", auth_source)
        self.assertNotIn(".sl-auth-view-inset", css)
        self.assertIn('language_selector("language_auth")', auth_source)

    def test_landing_nav_does_not_escape_flow_or_pull_up_content(self):
        css = STYLESHEET.read_text(encoding="utf-8")
        rules = re.findall(r"\.st-key-landing_nav\s*\{([^}]*)\}", css, re.I)

        self.assertTrue(rules, "landing navbar rules should exist")
        for body in rules:
            self.assertNotRegex(body, r"position\s*:\s*(?:sticky|fixed|absolute)")
            self.assertNotRegex(body, r"margin-top\s*:\s*-")
            self.assertNotRegex(body, r"margin\s*:\s*-\s*\d")
            self.assertNotRegex(body, r"transform\s*:")

    def test_page_header_stays_in_normal_flow(self):
        css = STYLESHEET.read_text(encoding="utf-8")
        match = re.search(r"\.sl-page-header\s*\{([^}]*)\}", css, re.I)

        self.assertIsNotNone(match, "page header rule should exist")
        self.assertRegex(match.group(1), r"position\s*:\s*relative")

    def test_landing_navigation_uses_the_active_theme_surface(self):
        css = STYLESHEET.read_text(encoding="utf-8")
        rules = re.findall(r"\.st-key-landing_nav\s*\{([^}]*)\}", css, re.I)

        self.assertTrue(rules, "landing navbar rules should exist")
        self.assertIn("background: var(--sl-bg)", rules[0])


if __name__ == "__main__":
    unittest.main()
