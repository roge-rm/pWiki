"""Exercise the four desktop steps with Tk and an offline catalogue."""

import os
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

import desktop
from card_picker import CardPicker, DEVICES
from kiwix_source import DOWNLOADS, KiwixSource


def snapshot(edition):
    name = f"wikipedia_en_top_{edition}_2026-09.zim"
    return KiwixSource("Best of Wikipedia", name, 10, "2026-09", DOWNLOADS + name)


@unittest.skipIf(sys.platform.startswith("linux") and not os.getenv("DISPLAY"), "Run under Xvfb")
class PickerTest(unittest.TestCase):
    def test_restore_article_text(self):
        mini, full = snapshot("mini"), snapshot("nopic")
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(desktop, "SETTINGS", Path(folder) / "builder.json"), \
                patch.object(desktop, "cached_sources", return_value=(mini, full)), \
                patch.object(CardPicker, "load_sources"):
            def open_picker():
                window = tk.Tk()
                window.withdraw()
                return CardPicker(window, None, Path(folder), None)

            picker = open_picker()
            try:
                picker.device.set(DEVICES["palm-internal"])
                picker.change_device()
                picker.go(2)
                self.assertEqual(picker.card_capacity.get(), "4 MB")
                picker.go(3)
                self.assertEqual(picker.builder.source, mini)
                picker.detail.set("Article sections")
                picker.apply_detail()
                picker.topic_controls["history"][2].invoke()
                self.assertEqual(picker.selections()["history"], "sections")
                self.assertEqual(picker.builder.source, full)
                picker.destination.set(folder)
                picker.go(4)
                self.assertIsNotNone(picker.plan)
            finally:
                picker.close()

            picker = open_picker()
            try:
                self.assertEqual(picker.builder.device, "palm-internal")
                self.assertEqual(picker.destination.get(), folder)
                picker.go(3)
                self.assertEqual(picker.detail.get(), "Article sections")
                self.assertEqual(picker.selections()["history"], "sections")
                picker.topic_controls["geography"][2].invoke()
                self.assertEqual(picker.selections()["geography"], "sections")
                self.assertEqual(picker.builder.source, full)
                picker.detail.set("Introductions")
                picker.apply_detail()
                self.assertEqual(picker.builder.source, mini)
            finally:
                picker.close()


if __name__ == "__main__":
    unittest.main()
