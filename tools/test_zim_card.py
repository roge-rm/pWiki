"""Focused checks for the desktop card builder."""

from pathlib import Path
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch

from wikipedia import ArticleHTML, selected_title
from zim_card import ZimCardBuilder


class BuilderTest(unittest.TestCase):
    def test_title_list(self):
        self.assertEqual(selected_title("C# (programming language)"), "C# (programming language)")
        self.assertEqual(selected_title("https://en.m.wikipedia.org/wiki/C%23#History"), "C#")
        self.assertEqual(selected_title("//en.wikipedia.org/wiki/Solar_System"), "Solar System")
        self.assertEqual(selected_title("https://fr.wikipedia.org/wiki/Paris"), "")

    def test_empty_attributes(self):
        parser = ArticleHTML("Example", False)
        parser.feed("<p class style>Example</p>")
        parser.close()
        self.assertEqual(parser.records, [{"kind": "paragraph", "text": "Example"}])

    def test_local_mini(self):
        builder = ZimCardBuilder("wikipedia_en_top_mini_2026-06.zim")
        plan = builder.plan(builder.preset("1gb"))
        self.assertTrue(all(not sections for _, sections, _ in plan.selections))

    @patch.dict("sys.modules", {"libzim": ModuleType("libzim"), "libzim.reader": ModuleType("libzim.reader")})
    def test_cancel_extraction(self):
        def cancel(message, completed, total):
            if message == "Checking links":
                raise InterruptedError("Build cancelled.")

        with tempfile.TemporaryDirectory() as folder, patch("zim_card.WikipediaZim") as source:
            source.return_value.find.return_value = ("Water", "Water")
            source.return_value.article.return_value = [{"kind": "paragraph", "text": "Water"}]
            destination = Path(folder)
            old = destination / "Wikipedia.pwk"
            old.write_bytes(b"old")
            builder = ZimCardBuilder(__file__, executable=__file__)
            with self.assertRaises(InterruptedError):
                builder.build(builder.plan(builder.preset("16mb")), destination, cancel, replace=True)
            self.assertEqual(old.read_bytes(), b"old")
            self.assertEqual(list(destination.iterdir()), [old])


if __name__ == "__main__":
    unittest.main()
