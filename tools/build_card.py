#!/usr/bin/env python3
"""Build a pWiki card folder from selected English Wikipedia articles."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import shutil
import tempfile
import time

from card_builder import check_reader
from pack import MAX_TEXT, clean, pack, sort_key
from wikipedia import WikipediaZim, selected_title


ROOT = Path(__file__).resolve().parents[1]
BUILD_ROOT = Path("/srv/debug/pWiki")
MODES = ("intro", "sections")


def link(title, **target):
    return {"kind": "link", "text": title[:MAX_TEXT], **target}


def load_titles(path):
    titles = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        title = selected_title(line)
        if not title:
            raise ValueError(f"{path}:{number}: expected an English Wikipedia title or URL")
        titles.append(title)
    if not titles:
        raise ValueError(f"{path}: no titles selected")
    return titles


def collect(source, selections, progress=None):
    last_update = 0.0

    def report(message, index, total):
        nonlocal last_update
        if progress:
            now = time.monotonic()
            if index == total or now - last_update >= 0.2:
                progress(message, index, total)
                last_update = now

    missing = defaultdict(list)
    requests = {}
    members = {}
    lookup = lru_cache(maxsize=32768)(source.find)
    for name, sections, titles in selections:
        members[name] = {}
        for index, title in enumerate(titles, 1):
            report(f"Looking up {name}", index, len(titles))
            found = lookup(title)
            if found is None:
                missing[name].append(title)
                continue
            path, canonical = found
            requests[path] = canonical, sections or requests.get(path, ("", False))[1]
            members[name][path] = title

    selected = {}
    seen = set()
    for index, (path, (title, sections)) in enumerate(requests.items(), 1):
        report("Reading articles", index, len(requests))
        key = sort_key(clean(title))
        if not key or len(key) > MAX_TEXT or key in seen:
            continue
        records = source.article(path, title, sections)
        if records:
            selected[path] = {"title": title, "records": records}
            seen.add(key)

    for index, article in enumerate(selected.values(), 1):
        report("Checking links", index, len(selected))
        for record in article["records"]:
            if record["kind"] != "link":
                continue
            target = record["target"]
            if sort_key(clean(target)) in seen:
                continue
            found = lookup(target)
            if found is not None:
                path, canonical = found
                record["text"] = clean(canonical)[:MAX_TEXT]
                record["target"] = canonical if path in selected else target

    pages = [{"title": "Packs", "records": []}]
    for name, paths in members.items():
        records = []
        for path, requested in paths.items():
            article = selected.get(path)
            if article is None:
                missing[name].append(requested)
            else:
                title = article["title"]
                records.append(link(title, target=title))
        if records:
            records.sort(key=lambda record: sort_key(clean(record["text"])))
            pages[0]["records"].append(link(name, target_page=len(pages)))
            pages.append({"title": name, "records": records})
    return list(selected.values()), pages, missing


def report_size(label, size):
    print(f"{label}: {size:,} bytes ({size / (1024 * 1024):.2f} MiB)")


def build_card(source, selections, executable, output, card):
    check_reader(executable, output)
    if card is not None and not card.is_dir():
        raise ValueError(f"card path must be a mounted directory: {card}")
    articles, pages, missing = collect(source, selections)
    for name, titles in missing.items():
        print(f"Missing from {name} ({len(titles)}):")
        for title in titles:
            print(f"  {title}")
    if not articles:
        raise ValueError("none of the selected articles can be included")

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pwiki-", dir=output.parent) as temporary:
        staged = Path(temporary)
        archive = staged / "Wikipedia.pwk"
        pack(articles, archive, pages)
        shutil.copyfile(executable, staged / "pWiki.exe")
        size = archive.stat().st_size
        total = size + (staged / "pWiki.exe").stat().st_size
        print(f"Articles: {len(articles):,} in {len(pages) - 1} packs")
        for page in pages[1:]:
            print(f"  {page['title']}: {len(page['records']):,}")
        report_size("Archive", size)
        report_size("Card files", total)
        if card is not None:
            free = shutil.disk_usage(card).free
            report_size(f"Free at {card}", free)
            if total > free:
                raise ValueError("collection does not fit on the card")
        else:
            print("Pass --card with the mounted card path to check available space.")

        output.mkdir(exist_ok=True)
        for filename in ("pWiki.exe", "Wikipedia.pwk"):
            (staged / filename).replace(output / filename)
    print(f"Ready to copy: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zim", type=Path, help="local English Wikipedia Kiwix ZIM")
    parser.add_argument("--vital", choices=MODES, help="include Wikipedia's Vital 1,000")
    parser.add_argument("--pack", nargs=3, action="append", default=[],
                        metavar=("NAME", "MODE", "FILE"),
                        help="add a named list of titles or URLs in intro or sections mode")
    parser.add_argument("--exe", type=Path, default=BUILD_ROOT / "ce/pWiki.exe")
    parser.add_argument("--output", type=Path, default=BUILD_ROOT / "card")
    parser.add_argument("--card", type=Path, help="mounted card directory to measure")
    args = parser.parse_args()
    packs = args.pack
    if args.vital:
        packs.insert(0, ("Vital 1,000", args.vital, ROOT / "packs/vital-1000.txt"))
    if not packs:
        parser.error("select at least one --vital or --pack")
    selections = []
    used_names = set()
    try:
        for name, mode, path in packs:
            name = clean(name)
            key = sort_key(name)
            if not name or len(name) > MAX_TEXT or key in used_names:
                raise ValueError("pack names must be unique and 1 to 120 characters")
            if mode not in MODES:
                raise ValueError(f"{name}: mode must be intro or sections")
            used_names.add(key)
            selections.append((name, mode == "sections", load_titles(Path(path))))
        build_card(WikipediaZim(args.zim), selections, args.exe, args.output, args.card)
    except ModuleNotFoundError as error:
        if error.name != "libzim":
            raise
        parser.exit(1, "Could not build collection: install Python libzim to read Kiwix ZIMs.\n")
    except (OSError, KeyError, RuntimeError, ValueError) as error:
        parser.exit(1, f"Could not build collection: {error}\n")


if __name__ == "__main__":
    main()
