"""The web app, driven headlessly with Streamlit's AppTest.

Skipped when Streamlit is not installed, since the command line and the
library do not need it, unless the REQUIRE_STREAMLIT environment variable
is set (as in the GitHub Actions job for the app), where a missing
Streamlit is an error.

AppTest does not run JavaScript, so the scrolling (loading more cards and
keeping the position) is only tested through the "Show more" button.
"""

import json
import os
import unittest
from pathlib import Path

try:
    from streamlit.testing.v1 import AppTest
except ImportError:  # pragma: no cover - depends on the environment
    if os.environ.get("REQUIRE_STREAMLIT"):
        raise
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

    def test_home_page_shows_the_modules_by_year(self):
        app = self.start()

        self.assertEqual(app.title[0].value, "Theorem finder")
        self.assertEqual([header.value for header in app.subheader], ["Year 1", "Year 2"])
        self.assertEqual(len(app.sidebar.button), 0)

        app.button(key="open-MATH40004_Calculus").click().run()
        self.assertEqual(app.title[0].value, "Calculus and Applications")
        app.button(key="nav-MATH50003_Lin_Alg").click().run()
        self.assertEqual(app.title[0].value, "Linear Algebra")
        self.assertEqual(app.query_params["module"], "MATH50003")
        app.button(key="nav-home").click().run()
        self.assertEqual(app.title[0].value, "Theorem finder")
        self.assertNotIn("module", app.query_params)

    def test_home_search_covers_every_module_and_back_returns_to_it(self):
        app = self.start()
        self.search(app, "taylor")

        self.assertIn("#### MATH50001 - Analysis II", [m.value for m in app.markdown])
        app.button(key="everywhere-MATH50001_Analysis_II-1.56-open").click().run()
        self.assertEqual(app.session_state.module, "MATH50001_Analysis_II")
        [b for b in app.button if b.label == "Back"][0].click().run()
        self.assertIsNone(app.session_state.module)
        self.assertIn("#### MATH50001 - Analysis II", [m.value for m in app.markdown])

    def test_opens_on_the_first_chapter(self):
        app = self.start(module="50003")

        self.assertEqual(app.title[0].value, "Linear Algebra")
        self.assertEqual(
            [header.value for header in app.subheader],
            ["Chapter 1 · Course Overview"],
        )

    def test_chapters_can_be_stepped_through_or_shown_together(self):
        app = self.start(module="50003")
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value(2).run()
        next_chapter = [b for b in app.button if b.label.startswith("Chapter 3 ·")][0]
        next_chapter.click().run()
        self.assertEqual(
            app.subheader[0].value,
            "Chapter 3 · Algebraic and geometric multiplicities of eigenvalues",
        )

        # All chapters load a batch at a time, as the reader scrolls (or
        # presses "Show more").
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value("all").run()
        self.assertLess(len(app.subheader), 16)
        while self.more_buttons(app):
            self.more_buttons(app)[0].click().run()
        self.assertEqual(len(app.subheader), 16)

    def more_buttons(self, app):
        return [b for b in app.button if b.label.startswith("Show more")]

    def test_search_shows_every_match_a_batch_at_a_time(self):
        app = self.start(module="50003")
        self.search(app, "linear map")

        caption = [c.value for c in app.caption if "most relevant first" in c.value][0]
        total = int(caption.split()[0])
        self.assertGreater(total, 15)
        self.assertEqual(len(self.badges(app)), 15)
        self.more_buttons(app)[0].click().run()
        self.assertEqual(len(self.badges(app)), min(total, 30))

        # Another search starts again from one batch.
        self.search(app, "eigenvalue")
        self.assertLessEqual(len(self.badges(app)), 15)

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
        app.button(key="search-MATH50001_Analysis_II-2.142-open").click().run()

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


    def badges(self, app):
        return [m.value for m in app.markdown if "badge[" in m.value]

    def test_kind_filter_hides_other_kinds(self):
        app = self.start(module="50003")
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value(12).run()
        app.pills(key="kinds-MATH50003_Lin_Alg").set_value(["Theorem"]).run()

        self.assertEqual(
            self.badges(app),
            [":blue-badge[Theorem 12.6]", ":blue-badge[Theorem 12.10]"],
        )

    def test_chapter_choice_survives_opening_a_result(self):
        app = self.start(module="50003")
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value(12).run()
        app.button(key="browse-MATH50003_Lin_Alg-12.6-open").click().run()
        app.button[0].click().run()  # Back

        self.assertEqual(
            app.subheader[0].value,
            "Chapter 12 · Cyclic Decomposition and Rational Canonical Form",
        )

    def test_details_list_indirect_prerequisites_and_offer_latex(self):
        app = self.start(module="50001", result="2.142")

        # 2.135 uses 2.50, so Heine-Borel depends on it indirectly.
        self.assertIn("Theorem 2.50", [button.label for button in app.button])
        self.assertIn("\\begin{theorem}[Heine-Borel Theorem]", app.code[0].value)

    def test_all_modules_search_groups_by_module(self):
        app = self.start(module="50003")
        self.search(app, "taylor")
        app.toggle(key="everywhere").set_value(True).run()

        self.assertIn("#### MATH50001 - Analysis II", [m.value for m in app.markdown])
        self.assertEqual(app.query_params["all"], "1")

        # Opening a match from another module switches to that module, and
        # going back returns to the same search.
        app.button(key="everywhere-MATH50001_Analysis_II-1.56-open").click().run()
        self.assertEqual(app.session_state.module, "MATH50001_Analysis_II")
        app.button[0].click().run()
        self.assertIn("#### MATH50001 - Analysis II", [m.value for m in app.markdown])

    def press(self, app, label):
        [button for button in app.button if button.label == label][0].click().run()
        self.assertFalse(app.exception)

    def test_flashcards_run_a_round_and_repeat_the_missed_ones(self):
        app = self.start(module="50003", mode="cards")
        app.selectbox(key="cards-chapter-MATH50003_Lin_Alg").set_value(7).run()

        # Chapter 7 has three results; miss one and know the other two.
        self.press(app, "Show statement")
        self.press(app, "Missed it")
        self.press(app, "Show statement")
        self.press(app, "Knew it")
        self.press(app, "Show statement")
        self.press(app, "Knew it")
        self.assertIn("2 known, 1 to review", app.warning[0].value)

        self.press(app, "Review the 1 missed")
        self.assertIn("Card 1 of 1", app.get("progress")[0].proto.text)

    def test_flashcards_offer_the_round_as_an_anki_deck(self):
        app = self.start(module="50003", mode="cards")
        app.selectbox(key="cards-chapter-MATH50003_Lin_Alg").set_value(7).run()

        button = app.get("download_button")[0]
        self.assertEqual(button.proto.label, "Export these 3 to Anki")

    def test_flashcards_keep_the_search_for_later(self):
        app = self.start(module="50003")
        self.search(app, "jordan")
        app.segmented_control(key="mode").set_value("cards").run()
        app.segmented_control(key="mode").set_value("explore").run()

        self.assertEqual(app.session_state.query, "jordan")

    def test_a_chapter_can_be_selected_and_studied_as_flashcards(self):
        app = self.start(module="50003")
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value(7).run()
        self.press(app, "Select all 3")

        self.assertTrue(any("**3 selected**" in m.value for m in app.markdown))
        self.press(app, "Study as flashcards")
        self.assertEqual(app.session_state.mode, "cards")
        self.assertEqual(app.selectbox(key="cards-chapter-MATH50003_Lin_Alg").value, "selection")
        self.assertIn("Card 1 of 3", app.get("progress")[0].proto.text)

    def test_search_matches_can_be_selected_and_their_boxes_ticked(self):
        app = self.start(module="50003")
        self.search(app, "jordan")
        caption = [c.value for c in app.caption if "most relevant first" in c.value][0]
        total = int(caption.split()[0])

        # Select all covers every match, not only the cards drawn so far.
        self.press(app, "Select all {}".format(total))
        self.assertEqual(len(app.session_state.picked["MATH50003_Lin_Alg"]), total)
        # Each card's box (drawn in the browser, so AppTest cannot click it)
        # is told that its result is selected.
        boxes = [e for e in app.get("bidi_component") if e.proto.component_name.endswith("pick_box")]
        self.assertTrue(boxes)
        self.assertTrue(all(json.loads(box.proto.json)["chosen"] for box in boxes))
        self.press(app, "Deselect all {}".format(total))
        self.assertEqual(app.session_state.picked["MATH50003_Lin_Alg"], [])

    def test_flashcards_fall_back_to_a_chapter_when_the_selection_is_cleared(self):
        app = self.start(module="50003")
        app.selectbox(key="chapter-MATH50003_Lin_Alg").set_value(7).run()
        self.press(app, "Select all 3")
        self.press(app, "Study as flashcards")
        app.segmented_control(key="mode").set_value("explore").run()
        self.press(app, "Clear")
        app.segmented_control(key="mode").set_value("cards").run()

        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="cards-chapter-MATH50003_Lin_Alg").value, 1)


if __name__ == "__main__":
    unittest.main()
