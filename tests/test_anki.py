"""Anki deck export."""

import unittest

from maths_modules import anki_deck, find_module
from maths_modules.anki import anki_note


class AnkiExportTests(unittest.TestCase):
    def setUp(self):
        self.catalog = find_module("50003")

    def note(self, number):
        """Return the four fields of one result's note."""
        return anki_note(self.catalog, self.catalog.get_result(number)).split("\t")

    def test_header_tells_anki_how_to_read_the_file(self):
        deck = anki_deck(self.catalog)
        header = [line for line in deck.splitlines() if line.startswith("#")]

        self.assertEqual(
            header,
            [
                "#separator:tab",
                "#html:true",
                "#notetype:Basic",
                "#deck:MATH 50003 - Linear Algebra",
                "#guid column:1",
                "#tags column:4",
                "#columns:ID\tFront\tBack\tTags",
            ],
        )
        # One line per result, each with exactly four fields.
        notes = [line for line in deck.splitlines() if not line.startswith("#")]
        self.assertEqual(len(notes), len(self.catalog.results))
        self.assertTrue(all(line.count("\t") == 3 for line in notes))

    def test_each_note_has_a_fixed_id(self):
        self.assertEqual(self.note("15.5")[0], "query-theorem:MATH50003_Lin_Alg:15.5")

    def test_front_names_the_result_and_its_chapter(self):
        front = self.note("15.5")[1]

        self.assertTrue(front.startswith("<b>Theorem 15.5</b> · Spectral Theorem<br>"))
        self.assertIn("Chapter 15: Linear maps on inner product spaces", front)

    def test_math_uses_anki_delimiters(self):
        back = self.note("15.5")[2]

        self.assertTrue(back.startswith(r"If \(T : V \to V\) is a self-adjoint"))
        self.assertNotIn("$", back)

    def test_html_special_characters_are_escaped(self):
        # 5.4 has a matrix written with &, which must reach MathJax intact.
        back = self.note("5.4")[2]

        self.assertIn(r"X &amp; Z \\ 0 &amp; Y", back)

    def test_back_lists_prerequisites(self):
        self.assertIn(
            "<small>Uses: Proposition 2.5, Proposition 14.10, Lemma 15.7</small>",
            self.note("15.5")[2],
        )

    def test_tags_give_module_chapter_and_kind(self):
        self.assertEqual(
            self.note("15.5")[3],
            "MATH50003_Lin_Alg MATH50003_Lin_Alg::chapter-15 theorem",
        )

    def test_a_subset_and_deck_name_can_be_chosen(self):
        results = self.catalog.get_chapter(7).results
        deck = anki_deck(self.catalog, results, deck="Revision::Linear Algebra")

        self.assertIn("#deck:Revision::Linear Algebra\n", deck)
        self.assertEqual(deck.count("query-theorem:"), 3)


if __name__ == "__main__":
    unittest.main()
