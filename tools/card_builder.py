#!/usr/bin/env python3
"""Choose downloadable pWiki packs and make a card folder."""

import argparse
import hashlib
import hmac
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from urllib.parse import quote, urljoin
from urllib.request import Request, urlopen

from card_packs import CATALOGUE_LIMIT, MODES, assemble_card, file_sha256, load_catalogue, load_custom, plan_card


FROZEN = hasattr(sys, "_MEIPASS")
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent.parent
IN_CHECKOUT = not FROZEN and (ROOT / "Makefile").is_file()
DEBUG_ROOT = Path("/srv/debug/pWiki")
DEFAULT_CATALOGUE = (
    DEBUG_ROOT / "downloads/packs/catalogue.json" if IN_CHECKOUT else ROOT / "catalogue.json"
)
DEFAULT_EXE = DEBUG_ROOT / "ce/pWiki.exe" if IN_CHECKOUT else ROOT / "pWiki.exe"
READERS = DEBUG_ROOT if IN_CHECKOUT else ROOT
EXECUTABLES = {
    "hpc-sh3": DEFAULT_EXE,
    "hpc-arm": READERS / "hpcarm/pWiki.exe",
    "winmobile-arm": READERS / "mobile/pWiki.exe",
}
DEFAULT_CACHE = (
    Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    / "pWiki" / "packs"
    if IN_CHECKOUT or FROZEN else ROOT / "cache" / "packs"
)
DEFAULT_OUTPUT = (Path.home() if FROZEN else Path.cwd()) / "pWiki-card"
PRESETS = {"128mb": ("128 MB card", 126_000_000), "1gb": ("1 GB card", 998_000_000)}
EXE_NAME = "pWiki.exe"
ARCHIVE_NAME = "Wikipedia.pwk"
CHUNK_SIZE = 256 * 1024


def check_reader(reader, destination):
    if not reader.is_file():
        raise ValueError(f"Could not find the pWiki reader at {reader}.")
    output = destination / EXE_NAME
    resolved = output.resolve()
    for source in (*EXECUTABLES.values(), reader):
        if resolved == source.resolve() or (
                output.exists() and source.exists() and output.samefile(source)):
            raise ValueError("Choose a separate output folder to avoid replacing a pWiki reader.")


def format_size(size):
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):,.2f} MiB"
    if size >= 1024:
        return f"{size / 1024:,.1f} KiB"
    return f"{size:,} B"


def _existing_folder(destination):
    folder = Path(destination).expanduser().absolute()
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    if not folder.is_dir():
        raise ValueError(f"Destination is not a folder: {folder}")
    return folder


def available_space(destination):
    return shutil.disk_usage(_existing_folder(destination)).free


def _report(progress, message, completed=None, total=None):
    if progress is not None:
        progress(message, completed, total)


def _open_url(url):
    return urlopen(Request(url, headers={"User-Agent": "pWiki Card Builder/1"}), timeout=30)


def _exists(path):
    return path.exists() or path.is_symlink()


def _same_size(path, size):
    try:
        return path.is_file() and path.stat().st_size == size
    except OSError:
        return False


def _matches(path, topic):
    if not _same_size(path, topic.size):
        return False
    try:
        return hmac.compare_digest(file_sha256(path), topic.sha256)
    except OSError:
        return False


class CardBuilder:
    def __init__(self, catalogue_source=DEFAULT_CATALOGUE, cache=DEFAULT_CACHE,
                 executable=DEFAULT_EXE, *, pack_directory=None):
        self.cache = Path(cache).expanduser()
        self.executable = Path(executable).expanduser()
        self.pack_directory = Path(pack_directory).expanduser() if pack_directory else None
        self.catalogue_folder = None
        catalogue_url = None
        self.custom_directory = None
        source = os.fspath(catalogue_source)
        if source.lower().startswith(("https://", "http://")):
            with _open_url(source) as response:
                data = response.read(CATALOGUE_LIMIT + 1)
                catalogue_url = response.geturl()
            if len(data) > CATALOGUE_LIMIT:
                raise ValueError("The catalogue is too large.")
            with tempfile.TemporaryDirectory(prefix="pwiki-catalogue-") as folder:
                local = Path(folder) / "catalogue.json"
                local.write_bytes(data)
                self.catalogue = load_catalogue(local)
        else:
            local = Path(source).expanduser().absolute()
            self.catalogue = load_catalogue(local)
            self.catalogue_folder = local.parent
        self.pack_base_url = self.catalogue.pack_base_url or catalogue_url

    def close(self):
        if self.custom_directory is not None:
            self.custom_directory.cleanup()
            self.custom_directory = None

    def preset(self, name):
        if name == "1gb":
            return dict.fromkeys(self.catalogue.packs, "sections")
        if name == "128mb":
            compact = next(
                (key for key, topic in self.catalogue.packs.items()
                 if topic.name.casefold() == "vital 1,000"),
                next(iter(self.catalogue.packs), None),
            )
            if compact is not None:
                return {compact: "sections"}
            return {}
        raise ValueError(f"Unknown preset: {name}")

    def plan(self, selections, custom=None):
        return plan_card(self.catalogue, selections, custom=custom)

    def card_size(self, plan):
        if not self.executable.is_file():
            raise ValueError(f"Can't find the pWiki reader at {self.executable}.")
        return plan.archive_size + self.executable.stat().st_size

    def _pack_files(self, topic):
        folders = tuple(dict.fromkeys(
            folder for folder in (self.pack_directory, self.catalogue_folder) if folder is not None
        ))
        local = tuple(folder / topic.filename for folder in folders)
        return local, self.cache / (topic.sha256 + ".pwpack")

    def pack_status(self, pack_id):
        topic = self.catalogue.packs[pack_id]
        local, cached = self._pack_files(topic)
        if any(_same_size(path, topic.size) for path in local):
            return "local"
        if _same_size(cached, topic.size):
            return "cached"
        return "download" if self.pack_base_url else "missing"

    def download_size(self, selections):
        return sum(self.catalogue.packs[pack_id].size for pack_id in selections
                   if self.pack_status(pack_id) == "download")

    def _get_pack(self, pack_id, progress):
        topic = self.catalogue.packs[pack_id]
        local, cached = self._pack_files(topic)
        for path in (*local, cached):
            if _matches(path, topic):
                return path
        if not self.pack_base_url:
            if any(_exists(path) for path in (*local, cached)):
                raise ValueError(f"{topic.filename} is incomplete or damaged. Download it again.")
            folder = self.pack_directory or self.catalogue_folder
            raise ValueError(f"Can't find {topic.filename}. Put it in {folder}.")

        self.cache.mkdir(parents=True, exist_ok=True)
        if available_space(self.cache) < topic.size:
            raise ValueError(f"There isn't enough cache space to download {topic.name}.")
        url = urljoin(self.pack_base_url, quote(topic.filename, safe=""))
        label = f"Downloading {topic.name}"
        _report(progress, label, 0, topic.size)
        with tempfile.TemporaryDirectory(prefix=".pwiki-download-", dir=self.cache) as folder:
            pending = Path(folder) / topic.filename
            digest = hashlib.sha256()
            completed = 0
            last_update = time.monotonic()
            with _open_url(url) as response, pending.open("wb") as output:
                for chunk in iter(lambda: response.read(CHUNK_SIZE), b""):
                    completed += len(chunk)
                    if completed > topic.size:
                        raise ValueError(f"{topic.filename} is larger than the catalogue says.")
                    digest.update(chunk)
                    output.write(chunk)
                    now = time.monotonic()
                    if now - last_update >= 0.1:
                        _report(progress, label, completed, topic.size)
                        last_update = now
            if completed != topic.size or not hmac.compare_digest(digest.hexdigest(), topic.sha256):
                raise ValueError(f"{topic.filename} did not match the catalogue. Try downloading it again.")
            os.replace(pending, cached)
        _report(progress, label, topic.size, topic.size)
        return cached

    def prepare_custom(self, name, mode, titles, zim, progress=None):
        from build_card import collect, load_titles
        from pack import MAX_TEXT, clean, pack
        from wikipedia import WikipediaZim

        name = clean(name)
        if not name or len(name) > MAX_TEXT:
            raise ValueError("Use a custom pack name with 1 to 120 characters.")
        if mode not in MODES:
            raise ValueError("Choose introductions or article sections for the custom pack.")
        title_list = load_titles(Path(titles).expanduser())
        _report(progress, f"Reading {name} from the local Wikipedia ZIM")
        try:
            source = WikipediaZim(Path(zim).expanduser())
        except ModuleNotFoundError as error:
            if error.name == "libzim":
                raise ValueError("Install the optional Python libzim package to use a local ZIM.") from error
            raise
        articles, pages, missing = collect(source, [(name, mode == "sections", title_list)])
        missing_titles = tuple(missing.get(name, ()))
        if not articles:
            raise ValueError(f"The local ZIM has none of the {len(title_list):,} requested titles.")
        self.cache.mkdir(parents=True, exist_ok=True)
        pending = tempfile.TemporaryDirectory(prefix=".pwiki-custom-", dir=self.cache)
        try:
            output = Path(pending.name) / ARCHIVE_NAME
            pack(articles, output, pages)
            custom = load_custom(output, mode=mode)
        except BaseException:
            pending.cleanup()
            raise
        self.close()
        self.custom_directory = pending
        return custom, missing_titles

    def _check_destination(self, plan, destination, capacity, replace):
        check_reader(self.executable, destination)
        required = self.card_size(plan)
        if capacity is not None and required > capacity:
            raise ValueError(f"Card files use {format_size(required)}. The selected card allows "
                             f"{format_size(capacity)}.")
        free = available_space(destination)
        if required > free:
            raise ValueError(f"Card files use {format_size(required)}. Only {format_size(free)} is "
                             "free for the new copy.")
        for filename in (EXE_NAME, ARCHIVE_NAME):
            path = destination / filename
            if _exists(path):
                if path.is_symlink() or not path.is_file():
                    raise ValueError(f"Choose a folder without an item named {filename} other than a regular file.")
                if not replace:
                    raise ValueError(f"{filename} already exists. Confirm replacement or choose another folder.")

    def build(self, plan, destination, progress=None, capacity=None, replace=False):
        destination = Path(destination).expanduser().absolute()
        self._check_destination(plan, destination, capacity, replace)
        download = self.download_size(plan.pack_ids)
        if download and _existing_folder(self.cache).stat().st_dev == _existing_folder(destination).stat().st_dev:
            required = self.card_size(plan) + download
            if required > available_space(destination):
                raise ValueError(f"The downloads and card files need {format_size(required)} on this drive.")
        bundles = {pack_id: self._get_pack(pack_id, progress) for pack_id in plan.pack_ids}
        self._check_destination(plan, destination, capacity, replace)
        destination.mkdir(parents=True, exist_ok=True)

        last_update = 0.0

        def assemble_progress(completed, total):
            nonlocal last_update
            now = time.monotonic()
            if completed == total or now - last_update >= 0.1:
                _report(progress, "Building Wikipedia.pwk", completed, total)
                last_update = now

        with tempfile.TemporaryDirectory(prefix=".pwiki-build-", dir=destination) as folder:
            staged = Path(folder)
            _report(progress, "Building Wikipedia.pwk", 0, plan.article_count)
            assemble_card(plan, bundles, staged / ARCHIVE_NAME, progress=assemble_progress)
            shutil.copyfile(self.executable, staged / EXE_NAME)
            _report(progress, "Installing card files")
            self._install(staged, destination, replace)
        _report(progress, "Card files ready")
        return destination

    @staticmethod
    def _install(staged, destination, replace, archive_name=ARCHIVE_NAME, include_reader=True):
        existing_reader = destination / EXE_NAME
        existing_archive = destination / archive_name
        backup = staged / "previous.exe"
        lock = destination / ".pwiki-install"
        try:
            lock.mkdir()
        except FileExistsError as error:
            raise ValueError("This folder is busy installing pWiki files.") from error
        try:
            targets = (existing_reader, existing_archive) if include_reader else (existing_archive,)
            for path in targets:
                if _exists(path) and (not replace or path.is_symlink() or not path.is_file()):
                    raise ValueError(f"{path.name} changed during the build. Choose another folder or try again.")
            if not include_reader:
                os.replace(staged / archive_name, existing_archive)
                return
            if existing_reader.is_file():
                shutil.copyfile(existing_reader, backup)
            os.replace(staged / EXE_NAME, existing_reader)
            try:
                os.replace(staged / archive_name, existing_archive)
            except BaseException:
                if backup.is_file():
                    os.replace(backup, existing_reader)
                else:
                    existing_reader.unlink(missing_ok=True)
                raise
        finally:
            lock.rmdir()


def _show_topics(builder, selections):
    for number, (pack_id, topic) in enumerate(builder.catalogue.packs.items(), 1):
        mode = selections.get(pack_id, "skip")
        print(f"{number:2}  {topic.name:<30} {mode:<9} {len(topic.article_ids):>5,} articles  "
              f"{builder.pack_status(pack_id)}  [{pack_id}]")


def _print_plan(builder, plan, selections, destination, capacity):
    print(f"{plan.article_count:,} searchable articles")
    size = builder.card_size(plan)
    print(f"Card files: {size:,} bytes ({format_size(size)})")
    space = available_space(destination)
    print(f"Free in destination: {format_size(space)}")
    limit = min(space, capacity) if capacity is not None else space
    if size > limit:
        print(f"Choose fewer articles or free up at least {format_size(size - limit)}.")
    download = builder.download_size(selections)
    if download:
        print(f"Pack downloads: {format_size(download)}")
    missing = [builder.catalogue.packs[pack_id].filename for pack_id in selections
               if builder.pack_status(pack_id) == "missing"]
    if missing:
        print("Add these downloads before building:")
        for filename in missing:
            print(f"  {filename}")


def _apply_edits(selections, edits, pack_ids):
    for edit in edits.split():
        command, _, mode = edit.partition(":")
        remove = command.startswith("-")
        number = command[1:] if command.startswith(("+", "-")) else command
        if not number.isdecimal() or not 1 <= int(number) <= len(pack_ids):
            raise ValueError(f"Choose a topic number from 1 to {len(pack_ids)}.")
        pack_id = pack_ids[int(number) - 1]
        if remove:
            selections.pop(pack_id, None)
        elif not mode or mode in MODES:
            selections[pack_id] = mode or "sections"
        else:
            raise ValueError("Use intro or sections to choose article detail.")


def _ask_custom(builder):
    titles = input("Title-list file (Enter to skip): ").strip()
    if not titles:
        return None
    zim = input("Local Wikipedia ZIM file: ").strip()
    if not zim:
        raise ValueError("Choose a local Wikipedia ZIM for the title list.")
    name = input("Custom pack name [Custom titles]: ").strip() or "Custom titles"
    mode = input("Article detail [sections] (intro or sections): ").strip() or "sections"
    custom, missing = builder.prepare_custom(name, mode, titles, zim, _terminal_progress)
    _show_missing(missing)
    return custom


def _show_missing(missing):
    if missing:
        print("Titles missing from the custom pack:")
        for title in missing:
            print(f"  {title}")


def _interactive(builder, args):
    print(f"pWiki card builder  |  {builder.catalogue.snapshot}")
    print("1  128 MB card\n2  1 GB card\n3  Pick topics")
    preset = {"1": "128mb", "2": "1gb", "3": None}.get(
        input("Preset [1]: ").strip() or "1", False
    )
    if preset is False:
        raise ValueError("Choose preset 1, 2 or 3.")
    selections = builder.preset(preset) if preset else {}
    pack_ids = tuple(builder.catalogue.packs)
    while True:
        _show_topics(builder, selections)
        if selections:
            estimate = builder.plan(selections)
            print(f"{estimate.article_count:,} articles  |  {format_size(builder.card_size(estimate))}")
        edits = input("Changes (+4 adds, -4 removes, 4:intro changes detail, Enter continues): ").strip()
        if not edits:
            break
        try:
            changed = selections.copy()
            _apply_edits(changed, edits, pack_ids)
            selections = changed
        except ValueError as error:
            print(error)
    custom = _ask_custom(builder)
    plan = builder.plan(selections, custom)
    default = args.card or args.output or DEFAULT_OUTPUT
    destination = Path(input(f"Destination folder [{default}]: ").strip() or default).expanduser()
    capacity = PRESETS[preset][1] if preset else None
    _print_plan(builder, plan, selections, destination, capacity)
    if args.dry_run:
        return
    replaces = any(_exists(destination / name) for name in (EXE_NAME, ARCHIVE_NAME))
    question = "Replace the existing pWiki files" if replaces else "Build the card files"
    if input(question + "? [y/N]: ").strip().casefold() != "y":
        print("Build cancelled.")
        return
    result = builder.build(plan, destination, _terminal_progress, capacity, replace=replaces)
    print(f"Copy from {result}, or eject the card if you built directly to it.")


def _terminal_progress(message, completed, total):
    if completed is None or completed == 0:
        print(message, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", default=DEFAULT_CATALOGUE, help="catalogue.json file or its URL")
    parser.add_argument("--pack-dir", type=Path, help="folder containing packs downloaded by hand")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--list", action="store_true", help="list the available topic packs")
    parser.add_argument("--interactive", action="store_true", help="open the terminal picker")
    parser.add_argument("--preset", choices=PRESETS, help="start with a preset selection")
    parser.add_argument("--pack", action="append", nargs=2, metavar=("ID", "MODE"),
                        help="add a topic or change its mode to intro or sections")
    parser.add_argument("--omit", action="append", metavar="ID", help="remove a topic from the preset")
    parser.add_argument("--custom", nargs=3, metavar=("NAME", "MODE", "TITLES"),
                        help="add a custom title list from a local ZIM")
    parser.add_argument("--zim", type=Path, help="local Wikipedia ZIM for --custom")
    destinations = parser.add_mutually_exclusive_group()
    destinations.add_argument("--output", type=Path, help="output folder to make if needed")
    destinations.add_argument("--card", type=Path, help="existing mounted card folder")
    parser.add_argument("--replace", action="store_true", help="replace a previous pWiki card build")
    parser.add_argument("--dry-run", action="store_true", help="report sizes without writing to the destination")
    args = parser.parse_args()

    if args.custom and not args.zim:
        parser.error("--custom requires --zim.")
    if args.card and not args.card.is_dir():
        parser.error("--card must be an existing mounted folder.")
    builder = None
    try:
        builder = CardBuilder(args.catalogue, args.cache, args.exe, pack_directory=args.pack_dir)
        if args.list:
            print(builder.catalogue.snapshot)
            _show_topics(builder, {})
            return 0
        if args.interactive or not (args.preset or args.pack or args.custom):
            if not sys.stdin.isatty() and not args.interactive:
                parser.error("Choose --preset, --pack, --custom or --interactive.")
            _interactive(builder, args)
            return 0

        selections = builder.preset(args.preset) if args.preset else {}
        selections.update(args.pack or ())
        for pack_id in args.omit or ():
            if pack_id not in builder.catalogue.packs:
                raise ValueError(f"Unknown pack: {pack_id}")
            selections.pop(pack_id, None)
        custom = None
        if args.custom:
            custom, missing = builder.prepare_custom(*args.custom, args.zim, _terminal_progress)
            _show_missing(missing)
        plan = builder.plan(selections, custom)
        destination = args.card or args.output or DEFAULT_OUTPUT
        capacity = PRESETS[args.preset][1] if args.preset else None
        _print_plan(builder, plan, selections, destination, capacity)
        if not args.dry_run:
            result = builder.build(plan, destination, _terminal_progress, capacity, args.replace)
            print(f"Card files are in {result}.")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"Could not build the card. {error}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nBuild cancelled.", file=sys.stderr)
        return 1
    finally:
        if builder is not None:
            builder.close()


if __name__ == "__main__":
    raise SystemExit(main())
