#!/usr/bin/env python3
"""Make a pWiki card from a current Kiwix source or a local ZIM."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile

from build_card import MODES, collect, load_titles
from card_builder import (
    ARCHIVE_NAME, EXECUTABLES, DEFAULT_OUTPUT, EXE_NAME, FROZEN, IN_CHECKOUT,
    ROOT, CardBuilder, available_space, check_reader, format_size,
)
from kiwix_source import get_source, is_cached, list_sources
from pack import MAX_TEXT, clean, pack, sort_key
from wikipedia import WikipediaZim


if FROZEN:
    from desktop import DEFAULT_CACHE
else:
    DEFAULT_CACHE = (ROOT / "build" if IN_CHECKOUT else ROOT / "cache") / "zim"
VITAL = "vital-1-000"
DEFAULT_SOURCE = "wikipedia_en_top_mini"
DEVICES = {
    "hpc-sh3": "HP 360LX",
    "hpc-arm": "Jornada 720/728/820",
    "winmobile-arm": "Windows Mobile",
    "palm-card": "Palm card",
    "palm-internal": "Palm internal",
}
PDB_NAME = "Wikipedia.pdb"
RECORD_BYTES = 32768
PRESETS = {
    "2mb": ("2 MB", 1_900_000),
    "4mb": ("4 MB", 3_900_000),
    "6mb": ("6 MB", 5_900_000),
    "16mb": ("16 MB", 15_000_000),
    "32mb": ("32 MB", 31_000_000),
    "64mb": ("64 MB", 63_000_000),
    "128mb": ("128 MB", 126_000_000),
    "256mb": ("256 MB", 254_000_000),
    "512mb": ("512 MB", 510_000_000),
    "1gb": ("1 GB", 998_000_000),
}
SMALL_PRESETS = {"2mb": "vital-20", "4mb": "vital-40", "6mb": "vital-60",
                 "16mb": "vital-100", "32mb": "vital-250", "64mb": "vital-500"}
SMALL_TOPICS = {"vital-20": 20, "vital-40": 40, "vital-60": 60,
                "vital-100": 100, "vital-250": 250, "vital-500": 500}


@dataclass(frozen=True)
class Topic:
    name: str
    titles: tuple


@dataclass(frozen=True)
class CardPlan:
    selections: tuple
    article_count: int


def load_topics():
    folder = ROOT / "packs"
    vital = tuple(load_titles(folder / "vital-1000.txt"))
    topics = {VITAL: Topic("Vital 1,000", vital)}
    # Take every tenth title first so each selection spans the topical list.
    compact = tuple(title for offset in range(10) for title in vital[offset::10])
    for key, count in SMALL_TOPICS.items():
        topics[key] = Topic(f"Vital selection {count}", compact[:count])
    data = json.loads((folder / "topics.json").read_text(encoding="utf-8"))
    topics.update({key: Topic(topic["name"], tuple(topic["titles"]))
                   for key, topic in data.items()})
    return topics


def source_id(source):
    return source.filename.rsplit("_", 1)[0]


def write_database(archive, destination):
    """Store the PWK bytes as consecutive Palm database records."""
    size = archive.stat().st_size
    count = (size + RECORD_BYTES - 1) // RECORD_BYTES
    if not 1 <= count <= 65535:
        raise ValueError("Choose a smaller collection for Palm internal memory.")
    with archive.open("rb") as source, destination.open("wb") as database:
        database.write(struct.pack(">32sHH24x4s4sIIH", b"pWiki Wikipedia", 0, 1,
                                   b"PWIK", b"pWik", count + 1, 0, count))
        offset = database.tell() + count * 8 + 2
        for index in range(count):
            # Record attributes are zero in the high byte of the unique ID.
            database.write(struct.pack(">II", offset + index * RECORD_BYTES, index + 1))
        database.write(bytes(2))
        shutil.copyfileobj(source, database)


class ZimCardBuilder:
    def __init__(self, archive=None, cache=DEFAULT_CACHE, executable=None, *, source=None,
                 device="hpc-sh3"):
        if archive is not None and source is not None:
            raise ValueError("Choose a Kiwix download or a local ZIM.")
        self.archive = Path(archive).expanduser() if archive is not None else None
        self.cache = Path(cache).expanduser()
        self.override = Path(executable).expanduser() if executable is not None else None
        self.device = device
        self.source = source
        self.topics = load_topics()
        self.missing = {}

    @property
    def executable(self):
        return (self.override or EXECUTABLES[self.device]) if self.device in EXECUTABLES else None

    def check_reader(self, destination):
        if self.executable:
            check_reader(self.executable, destination)

    @property
    def filenames(self):
        if self.device == "palm-internal":
            return (PDB_NAME,)
        if self.device == "palm-card":
            return (ARCHIVE_NAME,)
        return (ARCHIVE_NAME, EXE_NAME)

    @property
    def introductions_only(self):
        filename = self.source.filename if self.source else self.archive.name if self.archive else ""
        return "_mini_" in filename.lower()

    @property
    def download_size(self):
        if self.source is None or is_cached(self.source, self.cache):
            return 0
        return self.source.size

    def preset(self, name):
        if name in SMALL_PRESETS:
            return {SMALL_PRESETS[name]: "intro"}
        if name == "128mb":
            return {VITAL: "intro"}
        if name == "256mb":
            return {VITAL: "sections", "history": "intro", "geography": "intro",
                    "physical-sciences": "intro"}
        if name in ("512mb", "1gb"):
            mode = "intro" if name == "512mb" else "sections"
            selection = dict.fromkeys((key for key in self.topics if key not in SMALL_TOPICS), mode)
            selection[VITAL] = "sections"
            return selection
        raise ValueError(f"Unknown preset {name}.")

    def plan(self, selections, custom=None):
        groups = []
        for topic_id, mode in selections.items():
            if topic_id not in self.topics:
                raise ValueError(f"Unknown topic {topic_id}.")
            if mode not in MODES:
                raise ValueError("Choose intro or sections.")
            topic = self.topics[topic_id]
            groups.append((topic.name, mode == "sections", topic.titles))
        if custom is not None:
            name, mode, path = custom
            name = clean(name)
            if (not name or len(name) > MAX_TEXT or mode not in MODES
                    or any(sort_key(name) == sort_key(group[0]) for group in groups)):
                raise ValueError("Choose a unique title-list name and an article detail.")
            groups.append((name, mode == "sections", tuple(load_titles(Path(path).expanduser()))))
        titles = {sort_key(clean(title)) for _, _, group in groups for title in group}
        if not titles:
            raise ValueError("Choose at least one topic or title list.")
        if self.introductions_only:
            groups = [(name, False, group) for name, _, group in groups]
        return CardPlan(tuple(groups), len(titles))

    def build(self, plan, destination, progress=None, capacity=None, replace=False):
        def report(message):
            if progress is not None:
                progress(message, None, None)

        self.missing = {}
        if self.archive is None and self.source is None:
            raise ValueError("Choose a Kiwix source or a local ZIM.")
        if self.archive is not None and not self.archive.is_file():
            raise ValueError(f"Could not open {self.archive}.")
        reader = self.executable
        destination = Path(destination).expanduser().absolute()
        self.check_reader(destination)
        free = available_space(destination)
        reader_size = reader.stat().st_size if reader else 0
        for name in self.filenames:
            path = destination / name
            if path.is_symlink() or (path.exists() and (not replace or not path.is_file())):
                raise ValueError(f"{path.name} already exists. Confirm replacement or choose another folder.")
        if free <= reader_size or (capacity is not None and capacity <= reader_size):
            raise ValueError("There is no room for a collection on the selected card.")
        try:
            import libzim.reader
        except ImportError as error:
            raise ValueError("Install libzim with python -m pip install libzim.") from error

        archive = self.archive if self.source is None else get_source(self.source, self.cache, progress)
        report(f"Reading articles from {archive.name}")
        articles, pages, self.missing = collect(WikipediaZim(archive), plan.selections, progress)
        if not articles:
            raise ValueError("This ZIM has none of the selected articles. Choose a different source.")

        destination.mkdir(parents=True, exist_ok=True)
        free = available_space(destination)
        with tempfile.TemporaryDirectory(prefix=".pwiki-build-", dir=destination) as folder:
            staged = Path(folder)
            output = staged / ARCHIVE_NAME
            report("Building Wikipedia.pwk")
            pack(articles, output, pages)
            if self.device == "palm-internal":
                report("Building Wikipedia.pdb")
                database = staged / PDB_NAME
                write_database(output, database)
                output.unlink()
                output = database
            required = output.stat().st_size + reader_size
            if capacity is not None and required > capacity:
                raise ValueError(f"Files use {format_size(required)}. The selected capacity is "
                                 f"{format_size(capacity)}. Choose fewer topics or introductions.")
            if required > free:
                raise ValueError(f"Files use {format_size(required)}. Only {format_size(free)} was free.")
            if reader:
                shutil.copyfile(reader, staged / EXE_NAME)
            self.check_reader(destination)
            report("Installing card files")
            CardBuilder._install(staged, destination, replace, output.name, bool(reader))
        return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="list topic IDs")
    parser.add_argument("--list-sources", action="store_true", help="list current Kiwix sources")
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--source", help="Kiwix source ID from --list-sources")
    sources.add_argument("--zim", type=Path, help="use an existing English Wikipedia ZIM")
    parser.add_argument("--preset", choices=PRESETS)
    parser.add_argument("--pack", action="append", nargs=2, metavar=("TOPIC", "MODE"),
                        help="include a topic in intro or sections mode")
    parser.add_argument("--omit", action="append", metavar="TOPIC", help="skip a topic from the preset")
    parser.add_argument("--custom", nargs=3, metavar=("NAME", "MODE", "TITLE_FILE"))
    parser.add_argument("--capacity-mb", type=int, help="limit card files to this many decimal MB")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--device", choices=DEVICES, default="hpc-sh3")
    parser.add_argument("--exe", type=Path, help="override the selected Windows reader")
    parser.add_argument("--replace", action="store_true", help="replace an existing card build")
    parser.add_argument("--dry-run", action="store_true", help="show source and title count without downloading")
    args = parser.parse_args()
    if args.capacity_mb is not None and args.capacity_mb <= 0:
        parser.error("--capacity-mb must be positive.")

    try:
        if args.list:
            for key, topic in load_topics().items():
                print(f"{key:<30} {len(topic.titles):>5,}  {topic.name}")
            return 0
        if args.list_sources:
            for item in list_sources():
                print(f"{source_id(item):<40} {format_size(item.size):>14}  {item.date}  {item.label}")
            return 0
        if not (args.preset or args.pack or args.custom):
            parser.error("Choose --preset, --pack or --custom. Use --list for topic IDs.")

        if args.device == "palm-internal" and not (args.preset or args.capacity_mb):
            args.capacity_mb = 4
        source = None
        if args.zim is None:
            wanted = args.source or DEFAULT_SOURCE
            source = next((item for item in list_sources() if source_id(item) == wanted), None)
            if source is None:
                raise ValueError(f"Kiwix does not list {wanted}. Run --list-sources or supply --zim.")
        builder = ZimCardBuilder(args.zim, args.cache, args.exe, source=source, device=args.device)
        selection = builder.preset(args.preset) if args.preset else {}
        selection.update(args.pack or ())
        for key in args.omit or ():
            if key not in builder.topics:
                raise ValueError(f"Unknown topic {key}.")
            selection.pop(key, None)
        plan = builder.plan(selection, args.custom)
        print(f"Device: {DEVICES[builder.device]}")
        print(f"Titles selected: {plan.article_count:,}")
        print(f"Source: {source.filename if source else args.zim}")
        if builder.introductions_only:
            print("This mini snapshot has introductions only.")
        if builder.download_size:
            print(f"Source download: about {format_size(builder.download_size)}")
        if args.dry_run:
            return 0
        capacity = (args.capacity_mb * 1_000_000 if args.capacity_mb is not None
                    else PRESETS[args.preset][1] if args.preset else None)

        def progress(message, completed, _total):
            if completed is None or completed == 0:
                print(message, flush=True)

        output = builder.build(plan, args.output, progress, capacity=capacity, replace=args.replace)
        for name, titles in builder.missing.items():
            print(f"Missing from {name} ({len(titles)}):")
            for title in titles:
                print(f"  {title}")
        print(f"Saved {', '.join(builder.filenames)} in {output}.")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Could not build the card. {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nBuild cancelled.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
