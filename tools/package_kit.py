#!/usr/bin/env python3
"""Prepare pWiki card and desktop downloads from checked card folders."""

import argparse
from html import escape
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from card_packs import export_packs, load_catalogue


ROOT = Path(__file__).resolve().parents[1]
DEBUG = Path("/srv/debug/pWiki")
CARD_FILES = ("pWiki.exe", "Wikipedia.pwk")
DESKTOP_FILES = (
    "tools/card_builder.py",
    "tools/card_packs.py",
    "tools/card_picker.py",
    "tools/build_card.py",
    "tools/pack.py",
    "tools/wikipedia.py",
    "ce/icons/pWiki-32.png",
    "packs/vital-1000.txt",
)
WINDOWS_LAUNCHER = (
    '@echo off\r\n'
    'cd /d "%~dp0"\r\n'
    'py -3 tools\\card_picker.py %*\r\n'
    'if errorlevel 1 pause\r\n'
)


def write_card_zip(source, output):
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=5) as kit:
        for name in CARD_FILES:
            kit.write(source / name, name)


def write_desktop_zip(reader, catalogue, output):
    folder = "pWiki-card-builder"
    files = [(ROOT / name, name) for name in DESKTOP_FILES]
    files.extend(((reader, "pWiki.exe"), (catalogue, "catalogue.json"),
                  (ROOT / "KIT.md", "README.md")))
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=5) as kit:
        for path, name in files:
            kit.write(path, f"{folder}/{name}")
        kit.writestr(f"{folder}/Open card builder.cmd", WINDOWS_LAUNCHER)


def write_index(output):
    catalogue = load_catalogue(output / "packs/catalogue.json")
    items = []
    for topic in catalogue.packs.values():
        size = f"{topic.size / 1024 ** 2:,.1f} MiB"
        items.append(f'<li><a href="packs/{escape(topic.filename)}">{escape(topic.name)}</a>'
                     f' <span>{size}</span></li>')
    if catalogue.pack_base_url:
        instructions = ("<p>The builder downloads the packs you select. You can also save them "
                        "beside the included catalogue for offline use.</p>")
    else:
        instructions = ('<p>Save the packs you want beside the included catalogue, or download the '
                        '<a href="packs/catalogue.json">catalogue</a> to use in a separate folder.</p>')
    page = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>pWiki downloads</title>
<style>
body{max-width:42rem;margin:3rem auto;padding:0 1.25rem;font:1rem/1.6 system-ui,sans-serif;color:#1b2d31;background:#f1f3ef}
h1,h2{line-height:1.2}a{color:#185952}ul{padding-left:1.2rem}li{margin:.25rem 0}span{color:#53696b}
</style>
<h1>pWiki downloads</h1>
<h2>Ready-to-copy cards</h2>
<ul>
<li><a href="pWiki-128MB.zip">128 MB card ZIP</a></li>
<li><a href="pWiki-1GB.zip">1 GB card ZIP</a></li>
</ul>
<h2>Build your own card</h2>
<p><a href="pWiki-card-builder.zip">Desktop card builder</a> · <a href="README.md">Instructions</a></p>
""" + instructions + """
<ul>
""" + "\n".join(items) + "\n</ul>\n</html>\n"
    (output / "index.html").write_text(page, encoding="utf-8")


def package(standard, expanded, snapshot, output, *, pack_base_url=None):
    if output.exists():
        raise ValueError(f"output already exists: {output}")
    for folder in (standard, expanded):
        for name in CARD_FILES:
            if not (folder / name).is_file():
                raise ValueError(f"missing card file: {folder / name}")
    for name in DESKTOP_FILES:
        if not (ROOT / name).is_file():
            raise ValueError(f"missing desktop file: {ROOT / name}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pwiki-kit-", dir=output.parent) as temporary:
        staged = Path(temporary) / "downloads"
        staged.mkdir()
        packs = staged / "packs"
        print("Exporting topic packs", flush=True)
        export_packs(expanded / "Wikipedia.pwk", packs, snapshot, pack_base_url=pack_base_url)
        print("Compressing the 128 MB and 1 GB card downloads", flush=True)
        write_card_zip(standard, staged / "pWiki-128MB.zip")
        write_card_zip(expanded, staged / "pWiki-1GB.zip")
        write_desktop_zip(expanded / "pWiki.exe", packs / "catalogue.json",
                          staged / "pWiki-card-builder.zip")
        shutil.copyfile(ROOT / "KIT.md", staged / "README.md")
        write_index(staged)
        staged.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--standard", type=Path, default=DEBUG / "card")
    parser.add_argument("--expanded", type=Path, default=DEBUG / "card-1gb")
    parser.add_argument("--snapshot", default="wikipedia_en_all_nopic_2026-06.zim")
    parser.add_argument("--output", type=Path, default=DEBUG / "downloads")
    parser.add_argument("--pack-base-url", help="HTTP or HTTPS folder serving these exact packs")
    args = parser.parse_args()
    try:
        package(args.standard, args.expanded, args.snapshot, args.output,
                pack_base_url=args.pack_base_url)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not prepare the download kit: {error}\n")
    print(f"Downloads are ready in {args.output}")


if __name__ == "__main__":
    main()
