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
    def test_new_folder(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(desktop, "SETTINGS", Path(folder) / "builder.json"), \
                patch.object(CardPicker, "load_sources"), \
                patch("card_picker.filedialog.askdirectory", return_value="") as browse, \
                patch("card_picker.simpledialog.askstring", return_value=None) as prompt, \
                patch("card_picker.messagebox.showerror") as error:
            window = tk.Tk()
            window.withdraw()
            picker = CardPicker(window, None, Path(folder), None)
            try:
                picker.go(4)
                target = Path(folder) / "pWiki-card"
                picker.destination.set(str(target))
                picker.output_button.invoke()
                self.assertEqual(browse.call_args.kwargs["initialdir"], folder)
                self.assertFalse(browse.call_args.kwargs["mustexist"])
                picker.folder_button.invoke()
                self.assertEqual(prompt.call_args.kwargs["initialvalue"], target.name)
                self.assertFalse(target.exists())
                self.assertEqual(picker.destination.get(), str(target))
                browse.return_value = folder
                picker.output_button.invoke()
                prompt.return_value = "My articles"
                picker.folder_button.invoke()
                target = Path(folder) / "My articles"
                self.assertTrue(target.is_dir())
                self.assertEqual(picker.destination.get(), str(target))
                error.assert_not_called()
                for name in ("My articles", "..", "../escape", r"..\escape", "C:escape"):
                    picker.destination.set(folder)
                    prompt.return_value = name
                    picker.folder_button.invoke()
                    error.assert_called_once()
                    error.reset_mock()
                    self.assertEqual(picker.destination.get(), folder)
                picker.set_busy(True)
                self.assertTrue(picker.folder_button.instate(["disabled"]))
            finally:
                picker.close()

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
