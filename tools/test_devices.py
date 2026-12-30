"""Check the reader selection and the Palm database layout."""

from pathlib import Path
import struct
import tempfile
from types import ModuleType
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from package_kit import package
from zim_card import EXECUTABLES, ZimCardBuilder


class DeviceTest(unittest.TestCase):
    def test_protect_readers(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            readers = {"hpc-sh3": root / "pWiki.exe",
                       "hpc-arm": root / "hpcarm/pWiki.exe",
                       "winmobile-arm": root / "mobile/pWiki.exe"}
            for device, reader in readers.items():
                reader.parent.mkdir(exist_ok=True)
                reader.write_text(device)
            with patch.dict(EXECUTABLES, readers):
                builder = ZimCardBuilder(__file__, executable=__file__)
                plan = builder.plan(builder.preset("4mb"))
                destinations = [reader.parent for reader in readers.values()]
                alias = root / "alias"
                try:
                    alias.symlink_to(root / "mobile", target_is_directory=True)
                except OSError:
                    pass  # Windows may require permission to create links.
                else:
                    destinations.append(alias)
                for destination in destinations:
                    with self.assertRaisesRegex(ValueError, "separate output folder"):
                        builder.build(plan, destination, replace=True)
                for device, reader in readers.items():
                    self.assertEqual(reader.read_text(), device)
                readers["hpc-arm"].unlink()
                with self.assertRaisesRegex(ValueError, "Could not find"):
                    ZimCardBuilder(device="hpc-arm").check_reader(root / "output")

    def test_kit_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            names = ("ce/pWiki.exe", "hpcarm/pWiki.exe", "mobile/pWiki.exe", "palm/pWiki.prc")
            for name in names:
                path = root / name
                path.parent.mkdir()
                path.write_text(name)
            package(root / names[0], root / "kit", root)
            with ZipFile(root / "kit/pWiki-card-builder.zip") as kit:
                for name in names:
                    entry = "pWiki-card-builder/" + name.removeprefix("ce/")
                    self.assertEqual(kit.read(entry).decode(), name)
            for device, name in zip(("hpc-sh3", "hpc-arm", "winmobile-arm"), names):
                self.assertEqual(ZimCardBuilder(device=device).executable, EXECUTABLES[device])
                self.assertTrue(str(EXECUTABLES[device]).endswith(name.removeprefix("ce/")))

    @patch.dict("sys.modules", {"libzim": ModuleType("libzim"), "libzim.reader": ModuleType("libzim.reader")})
    def test_palm_formats(self):
        with tempfile.TemporaryDirectory() as folder, patch("zim_card.WikipediaZim") as source:
            source.return_value.find.return_value = ("Water", "Water")
            source.return_value.article.return_value = [{"kind": "paragraph", "text": "Water " * 7000}]
            destination = Path(folder)
            reader = destination / "pWiki.exe"
            reader.write_bytes(b"unrelated")
            builder = ZimCardBuilder(__file__, device="palm-card")
            plan = builder.plan(builder.preset("4mb"))
            builder.build(plan, destination)
            archive = (destination / "Wikipedia.pwk").read_bytes()
            builder.device = "palm-internal"
            builder.build(plan, destination)
            path = destination / "Wikipedia.pdb"
            data = path.read_bytes()
            self.assertEqual(reader.read_bytes(), b"unrelated")
            self.assertEqual(data[:32].rstrip(bytes(1)), b"pWiki Wikipedia")
            self.assertEqual(data[60:68], b"PWIKpWik")
            count, = struct.unpack_from(">H", data, 76)
            self.assertEqual(count, 3)
            start = 80 + count * 8
            for i in range(count):
                self.assertEqual(struct.unpack_from(">II", data, 78 + i * 8),
                                 (start + i * 32768, i + 1))
            self.assertEqual(data[start:], archive)
            with self.assertRaises(ValueError):
                builder.build(plan, destination, replace=True, capacity=len(archive))
            self.assertEqual(path.read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
