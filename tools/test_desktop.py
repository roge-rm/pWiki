"""Checks for saved builder choices, offline reuse and source recommendations."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import desktop
from kiwix_source import DOWNLOADS, KiwixSource


def snapshot(collection="top", edition="mini", date="2026-09"):
    name = f"wikipedia_en_{collection}_{edition}_{date}.zim"
    return KiwixSource(collection, name, 10, date, DOWNLOADS + name)


class DesktopTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_settings(self):
        values = {"device": "palm-card", "capacity": "32mb", "preset": "custom",
                  "selections": {"history": "intro"}, "custom": ["Extra", "sections", "Titles.txt"],
                  "source": "auto", "destination": "Encyclopédie"}
        with patch.object(desktop, "SETTINGS", self.root / "prefs/builder.json"):
            self.assertEqual(desktop.load_settings(), {})
            desktop.save_settings(values)
            self.assertEqual(desktop.load_settings(), values)
            desktop.SETTINGS.write_text("{")
            self.assertEqual(desktop.load_settings(), {})
            desktop.SETTINGS.write_text('{"version":1,"selections":[],"custom":[3],"device":{}}')
            self.assertEqual(desktop.load_settings(), {})

    def test_recommend(self):
        top = snapshot()
        full = snapshot(edition="nopic")
        sources = [snapshot("chemistry"), snapshot("all"), full, top]
        self.assertEqual(desktop.recommend(sources, False), top)
        self.assertEqual(desktop.recommend(sources, True), full)
        self.assertIsNone(desktop.recommend([top], True))
        self.assertIsNone(desktop.recommend([snapshot("chemistry")], False))

    def cache_snapshot(self, item):
        path = self.root / item.filename
        path.write_bytes(b"test")
        receipt = dict(size=path.stat().st_size, mtime_ns=path.stat().st_mtime_ns,
                       url=item.url, sha256="0" * 64)
        path.with_suffix(".verified.json").write_text(json.dumps(receipt))
        return path

    def test_keep_cached_edition_online(self):
        previous = snapshot(date="2025-06")
        self.cache_snapshot(previous)
        current = snapshot()
        with patch("desktop.list_sources", return_value=[current]):
            available = desktop.sources(self.root)
        self.assertEqual(len(available), 2)
        self.assertEqual(desktop.recommend(available, False, self.root).filename, previous.filename)
        self.assertEqual(desktop.recommend(available, False), current)

    def test_offline(self):
        item = snapshot()
        path = self.cache_snapshot(item)
        with patch("desktop.list_sources", side_effect=OSError("offline")):
            self.assertEqual([s.filename for s in desktop.sources(self.root)], [item.filename])
            path.write_bytes(b"changed")
            with self.assertRaises(OSError):
                desktop.sources(self.root)

    def test_export_palm_reader(self):
        reader = self.root / "bundled.prc"
        reader.write_bytes(b"application")
        target = self.root / "pWiki.prc"
        with patch.object(desktop, "PALM_READER", reader):
            desktop.export_palm_reader(target)
            self.assertEqual(target.read_bytes(), b"application")
            reader.unlink()
            with self.assertRaises(OSError):
                desktop.export_palm_reader(target)
            self.assertEqual(target.read_bytes(), b"application")


if __name__ == "__main__":
    unittest.main()
