import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


class FrontendContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (FRONTEND / "index.html").read_text(encoding="utf-8")
        cls.js = (FRONTEND / "app.js").read_text(encoding="utf-8")
        cls.logic = (FRONTEND / "logic.js").read_text(encoding="utf-8")
        cls.css = (FRONTEND / "styles.css").read_text(encoding="utf-8")

    def test_required_dom_hooks_exist(self):
        ids = [
            "api-status", "theme-toggle", "engine-list", "error-banner",
            "engine-category", "engine-title", "engine-description",
            "run-button", "reset-button", "params-form", "params-fields",
            "run-status", "result-empty", "result-content", "metrics",
            "bars", "bar-note", "insight", "result-meta", "raw-json",
            "history-list", "clear-history", "footer-note", "footer-version",
        ]
        for element_id in ids:
            with self.subTest(element_id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_html_is_accessible_and_self_contained(self):
        self.assertIn('<html lang="en"', self.html)
        self.assertIn('name="viewport"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn('class="skip-link"', self.html)
        self.assertIn('role="alert"', self.html)
        self.assertNotIn("http://", self.html)
        self.assertNotIn("https://", self.html)
        self.assertNotIn("<style", self.html)
        self.assertNotIn(' style="', self.html)
        for button in re.findall(r"<button\b[^>]*>", self.html):
            self.assertIn('type="button"', button)

    def test_scripts_are_module_and_escape_unsafe_patterns(self):
        self.assertIn('<script type="module" src="/app.js"></script>', self.html)
        self.assertIn('from "./logic.js"', self.js)
        for unsafe in ("innerHTML", "outerHTML", "document.write", "eval(",
                       "new Function", "http://", "https://"):
            with self.subTest(pattern=unsafe):
                self.assertNotIn(unsafe, self.js)
        self.assertIn('api("/api/run"', self.js)
        self.assertIn("textContent", self.js)

    def test_logic_module_exports_testable_helpers(self):
        for name in ("clampNumber", "buildRunBody", "parseHash", "pickEngine",
                     "formatNumber", "formatPercent", "formatDuration",
                     "formatClock", "metricTone", "barWidth", "historyLabel",
                     "makeHistoryEntry", "pushHistory", "validateHistory"):
            with self.subTest(name=name):
                self.assertIn(f"export function {name}", self.logic)

    def test_css_supports_theme_responsiveness_and_motion_preferences(self):
        self.assertIn("--accent", self.css)
        self.assertIn('[data-theme="light"]', self.css)
        self.assertIn("@media (max-width: 640px)", self.css)
        self.assertIn(":focus-visible", self.css)
        self.assertIn("prefers-reduced-motion", self.css)
        self.assertIn("progress.bar-progress", self.css)


if __name__ == "__main__":
    unittest.main()
