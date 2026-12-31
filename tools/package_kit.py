#!/usr/bin/env python3
"""Package the pWiki card builder for download."""

import argparse
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
DEBUG = Path("/srv/debug/pWiki")
DESKTOP_FILES = (
    "tools/card_builder.py",
    "tools/card_packs.py",
    "tools/card_picker.py",
    "tools/desktop.py",
    "tools/build_card.py",
    "tools/kiwix_source.py",
    "tools/pack.py",
    "tools/wikipedia.py",
    "tools/zim_card.py",
    "ce/icons/pWiki-32.png",
    "packs/topics.json",
    "packs/vital-1000.txt",
)
WINDOWS_LAUNCHER = (
    '@echo off\r\n'
    'cd /d "%~dp0"\r\n'
    'if exist ".venv\\Scripts\\python.exe" (\r\n'
    '    ".venv\\Scripts\\python.exe" tools\\card_picker.py %*\r\n'
    ') else (\r\n'
    '    py -3 tools\\card_picker.py %*\r\n'
    ')\r\n'
    'if errorlevel 1 pause\r\n'
)


def write_desktop_zip(reader, output, build_root):
    folder = "pWiki-card-builder"
    files = [(ROOT / name, name) for name in DESKTOP_FILES]
    files.extend(((reader, "pWiki.exe"), (ROOT / "KIT.md", "README.md")))
    files.extend((build_root / name, name) for name in (
        "hpcarm/pWiki.exe", "mobile/pWiki.exe", "palm/pWiki.prc"))
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=5) as kit:
        for path, name in files:
            kit.write(path, f"{folder}/{name}")
        kit.writestr(f"{folder}/Open card builder.cmd", WINDOWS_LAUNCHER)


def write_index(output):
    page = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>pWiki downloads</title>
<style>
body{max-width:42rem;margin:3rem auto;padding:0 1.25rem;font:1rem/1.6 system-ui,sans-serif;color:#1b2d31;background:#f1f3ef}
h1{line-height:1.2}a{color:#185952}
</style>
<h1>pWiki card builder</h1>
<p>Choose a current English Wikipedia snapshot from Kiwix and build a collection on your computer.</p>
<p><a href="pWiki-card-builder.zip">Desktop card builder</a> · <a href="README.md">Instructions</a></p>
</html>
"""
    (output / "index.html").write_text(page, encoding="utf-8")


def package(reader, output, build_root=DEBUG):
    if output.exists():
        raise ValueError(f"output already exists: {output}")
    if not reader.is_file():
        raise ValueError(f"missing Windows CE reader: {reader}")
    for name in DESKTOP_FILES:
        if not (ROOT / name).is_file():
            raise ValueError(f"missing desktop file: {ROOT / name}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pwiki-kit-", dir=output.parent) as temporary:
        staged = Path(temporary) / "downloads"
        staged.mkdir()
        write_desktop_zip(reader, staged / "pWiki-card-builder.zip", build_root)
        shutil.copyfile(ROOT / "KIT.md", staged / "README.md")
        write_index(staged)
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-root", type=Path, default=DEBUG)
    parser.add_argument("--exe", type=Path, help="override the HP 360LX reader")
    parser.add_argument("--output", type=Path, default=DEBUG / "tools-kit")
    args = parser.parse_args()
    try:
        package(args.exe or args.build_root / "ce/pWiki.exe", args.output, args.build_root)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not prepare the download kit: {error}\n")
    print(f"Downloads are ready in {args.output}")


if __name__ == "__main__":
    main()
