"""The web app, driven headlessly with Streamlit's AppTest.

Skipped when Streamlit is not installed, since the command line and the
library do not need it.
"""

import unittest
from pathlib import Path

try:
    from streamlit.testing.v1 import AppTest
except ImportError:  # pragma: no cover - depends on the environment
    AppTest = None


APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit.py")


@unittest.skipIf(AppTest is None, "Streamlit is not installed")
class StreamlitAppTests(unittest.TestCase):
    def start(self, **params):
        """Run the app, opened at a URL with these query parameters."""
        app = AppTest.from_file(APP, default_timeout=30)
        for name, value in params.items():
            app.query_params[name] = value
        app.run()
        self.assertFalse(app.exception)
        return app

    def search(self, app, text):
        app.text_input(key="query").set_value(text).run()
        self.assertFalse(app.exception)

    def test_opens_on_the_first_chapter(self):
        app = self.start(module="50003")

        self.assertEqual(app.title[0].value, "Linear Algebra")
        self.assertEqual(
            [header.value for header in app.subheader],
            ["Chapter 2 · Some revision from 1st Year Linear Algebra"],
        )

    def test_chapters_can_be_stepped_through_or_shown_together(self):
        app = self.start(module="50003")
        next_chapter = [b for b in app.button if b.label.startswith("Chapter 3 ·")][0]
        next_chapter.click().run()
        self.assertEqual(
            app.subheader[0].value,
            "Chapter 3 · Algebraic and geometric multiplicities of eigenvalues",
        )

        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value("all").run()
        self.assertEqual(len(app.subheader), 15)

    def test_phrase_search_puts_the_named_theorem_first(self):
        app = self.start(module="50003")
        self.search(app, "spectral theorem")

        self.assertEqual(app.markdown[0].value, ":blue-badge[Theorem 15.5]")
        self.assertEqual(app.query_params["q"], "spectral theorem")

    def test_numbers_are_looked_up_in_order(self):
        app = self.start(module="50001")
        self.search(app, "2.142 1.59")

        badges = [m.value for m in app.markdown if "badge[" in m.value]
        self.assertEqual(badges[:2], [":blue-badge[Theorem 2.142]", ":blue-badge[Theorem 1.59]"])

    def test_command_line_query_switches_module(self):
        app = self.start(module="50001")
        self.search(app, '50003 -m "cyclic decomposition"')

        self.assertEqual(app.session_state.module, "MATH50003_Lin_Alg")
        self.assertEqual(app.session_state.query, "cyclic decomposition")
        self.assertEqual(app.title[0].value, "Linear Algebra")

    def test_unknown_numbers_and_modules_are_reported(self):
        app = self.start(module="50003")
        self.search(app, "99.9")
        self.assertIn("numbered 99.9", app.warning[0].value)

        self.search(app, "12345 1.2")
        self.assertIn("12345", app.error[0].value)

    def test_details_show_both_directions_of_the_dependency_graph(self):
        app = self.start(module="50001")
        self.search(app, "heine borel")
        app.button(key="search-open-2.142").click().run()

        self.assertEqual(app.query_params["result"], "2.142")
        labels = [button.label for button in app.button]
        self.assertIn("Lemma 2.141 · Compact metric spaces are bounded", labels)
        self.assertIn("Theorem 2.159 · Extreme Value Theorem", labels)

        # Following a "used by" link opens that result.
        app.button(key="detail-used-by-2.159").click().run()
        self.assertEqual(app.session_state.selected, "2.159")

    def test_a_shared_link_opens_the_result_through_an_alias(self):
        app = self.start(module="50012", result="12.6")

        self.assertEqual(app.session_state.module, "MATH50003_Lin_Alg")
        self.assertIn("### Cyclic Decomposition Theorem", [m.value for m in app.markdown])


if __name__ == "__main__":
    unittest.main()
