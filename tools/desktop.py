"""Writable desktop folders, saved choices and Kiwix recommendations."""

import json
from http.client import HTTPException
import os
from pathlib import Path
import shutil
import sys
import tempfile

from card_builder import EXECUTABLES, READERS, ROOT
from kiwix_source import DOWNLOADS, FILENAME, KiwixSource, download_context, is_cached, list_sources


def user_folders():
    home = Path.home()
    if sys.platform == "darwin":
        library = home / "Library"
        return library / "Application Support/pWiki", library / "Caches/pWiki"
    if sys.platform == "win32":
        base = Path(os.getenv("LOCALAPPDATA") or home / "AppData/Local") / "pWiki"
        return base, base / "Cache"
    config = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
    cache = Path(os.getenv("XDG_CACHE_HOME") or home / ".cache")
    return config / "pWiki", cache / "pWiki"


CONFIG_DIR, CACHE_DIR = user_folders()
SETTINGS = CONFIG_DIR / "builder.json"
DEFAULT_CACHE = CACHE_DIR / "zim"
DEFAULT_OUTPUT = Path.home() / "pWiki-card"
PALM_READER = READERS / "palm/pWiki.prc"


def load_settings():
    try:
        if SETTINGS.stat().st_size > 256 * 1024:
            return {}
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(data, dict) or data.get("version") != 1:
        return {}
    values = {}
    for key in ("device", "capacity", "preset", "source", "archive", "destination"):
        value = data.get(key)
        if isinstance(value, str) and value and "\0" not in value:
            values[key] = value
    selection = data.get("selections")
    if isinstance(selection, dict) and all(mode in ("intro", "sections") for mode in selection.values()):
        values["selections"] = selection
    custom = data.get("custom")
    if (isinstance(custom, list) and len(custom) == 3 and custom[1] in ("intro", "sections")
            and all(isinstance(item, str) and item and "\0" not in item for item in custom)):
        values["custom"] = custom
    return values


def save_settings(values):
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SETTINGS.parent) as folder:
        pending = Path(folder) / SETTINGS.name
        pending.write_text(json.dumps({**values, "version": 1}), encoding="utf-8")
        pending.replace(SETTINGS)


def export_palm_reader(destination):
    target = Path(destination)
    if target.resolve() == PALM_READER.resolve():
        return
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        staged = Path(folder) / "pWiki.prc"
        shutil.copyfile(PALM_READER, staged)
        staged.replace(target)


def cached_sources(cache):
    found = []
    for path in Path(cache).expanduser().glob("wikipedia_en_*.zim"):
        match = FILENAME.fullmatch(path.name)
        if not match:
            continue
        collection, edition, date = match.groups()
        name = {"top": "Best of Wikipedia", "all": "All of Wikipedia"}.get(
            collection, collection.replace("-", " ").title())
        detail = "introductions" if edition == "mini" else "no pictures"
        try:
            size = path.stat().st_size
        except OSError:
            continue
        item = KiwixSource(f"{name} ({detail})", path.name, size, date, DOWNLOADS + path.name)
        if is_cached(item, cache):
            found.append(item)
    return tuple(sorted(found, key=lambda source: (source.size, source.filename)))


def sources(cache):
    saved = {item.filename: item for item in cached_sources(cache)}
    try:
        live = list_sources()
    except (OSError, ValueError, HTTPException, EOFError):
        if not saved:
            raise
    else:
        saved.update((item.filename, item) for item in live)
    return tuple(sorted(saved.values(), key=lambda source: (source.size, source.filename)))


def recommend(sources, sections, cache=None):
    """Prefer general collections already on disk and avoid topic-specific archives."""
    options = []
    for source in sources:
        match = FILENAME.fullmatch(source.filename)
        if not match:
            continue
        collection, edition, date = match.groups()
        if collection not in ("top", "all") or (sections and edition == "mini"):
            continue
        cached = cache is not None and is_cached(source, cache)
        priority = (cached, collection == "top", edition == "mini", date)
        options.append((priority, source))
    return max(options, key=lambda item: item[0])[1] if options else None


def self_test():
    """Exercise the packaged Tk, TLS, ZIM library and reader files offline."""
    import tkinter as tk
    from tkinter import ttk

    from libzim.writer import Creator, Item, StringProvider
    from zim_card import ZimCardBuilder

    class Sample(Item):
        def get_path(self):
            return "Water"

        def get_title(self):
            return "Water"

        def get_mimetype(self):
            return "text/html"

        def get_contentprovider(self):
            return StringProvider("<p>Water is a liquid.</p>")

        def get_hints(self):
            return {}

    window = tk.Tk()
    try:
        window.withdraw()
        icon = tk.PhotoImage(file=str(ROOT / "ce/icons/pWiki-32.png"))
        ttk.Button(window, image=icon).pack()
        window.update_idletasks()
    finally:
        window.destroy()

    download_context()
    for path in EXECUTABLES.values():
        if not path.read_bytes().startswith(b"MZ"):
            raise RuntimeError(f"Missing Windows reader in {path}.")
    if PALM_READER.read_bytes()[60:68] != b"applpWik":
        raise RuntimeError("Missing Palm reader.")
    with tempfile.TemporaryDirectory() as folder:
        directory = Path(folder)
        path = directory / "sample.zim"
        with Creator(path).config_nbworkers(1) as writer:
            writer.add_metadata("Date", "2026-01-01")
            writer.add_item(Sample())
        del writer
        titles = directory / "sample.txt"
        titles.write_text("Water", encoding="utf-8")
        builder = ZimCardBuilder(path)
        plan = builder.plan({}, ("Sample", "intro", titles))
        builder.build(plan, directory)
        builder.device = "palm-internal"
        builder.build(plan, directory)
        archive = (directory / "Wikipedia.pwk").read_bytes()
        database = (directory / "Wikipedia.pdb").read_bytes()
        if ("Water is a liquid.".encode("utf-16le") not in archive
                or database[60:68] != b"PWIKpWik" or not database.endswith(archive)):
            raise RuntimeError("Could not build the sample collection.")
