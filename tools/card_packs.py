#!/usr/bin/env python3
"""Export downloadable topic packs and assemble pWiki card archives."""

import argparse
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
from struct import Struct
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Optional
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from pack import ENTRY, HEADER, KINDS, MAX_TEXT, NO_LINK, RECORD, clean, encode, sort_key
from pack import write_article

CATALOGUE_NAME = "catalogue.json"
MODES = ("intro", "sections")
ARCHIVE_LIMIT = 0x80000000
ARTICLE_LIMIT = 16 * 1024 * 1024
CATALOGUE_LIMIT = 32 * 1024 * 1024
ENTRY_LIMIT = 100_000
MAX_PACKS = 256
UINT32 = Struct("<I")
UINT16 = Struct("<H")
HEADING = KINDS["heading"]
LINK = KINDS["link"]
CONTINUATION = 5
RECORD_OVERHEAD = RECORD.size + UINT16.size
SOURCE_LABEL = encode("Source")
CONTROL = re.compile(r"[\x00-\x1f]")
PACK_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HASH = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Article:
    title: str
    size: int
    intro_end: int
    source_start: int

    @property
    def intro_size(self):
        return self.intro_end + self.size - self.source_start


@dataclass(frozen=True)
class TopicPack:
    name: str
    filename: str
    size: int
    sha256: str
    article_ids: tuple


@dataclass(frozen=True)
class Catalogue:
    source_id: str
    snapshot: str
    articles: tuple
    packs: dict
    pack_base_url: Optional[str] = None


@dataclass(frozen=True)
class ArchiveIndex:
    titles: tuple
    offsets: tuple
    article_count: int

    def read(self, stream, index):
        offset, end = self.offsets[index:index + 2]
        stream.seek(offset)
        data = stream.read(end - offset)
        if len(data) != end - offset:
            raise ValueError("The pWiki archive was truncated.")
        return data


@dataclass(frozen=True)
class CustomPack:
    path: Path
    index: ArchiveIndex
    articles: tuple
    topics: tuple
    mode: str


@dataclass(frozen=True)
class Selection:
    article: Article
    source_index: int
    pack_id: Optional[str]
    sections: bool


@dataclass(frozen=True)
class CardPlan:
    catalogue: Catalogue
    pack_ids: tuple
    custom: Optional[CustomPack]
    entries: tuple
    topics: tuple
    archive_size: int

    @property
    def article_count(self):
        return len(self.entries)


def _stream_sha256(stream):
    digest = sha256()
    stream.seek(0)
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    return digest.hexdigest()


def file_sha256(path):
    with open(path, "rb") as stream:
        return _stream_sha256(stream)


def check_title(title):
    if not isinstance(title, str) or not 1 <= len(title) <= MAX_TEXT or clean(title) != title:
        raise ValueError("A title or pack name is invalid.")
    try:
        encode(title)
    except UnicodeError as error:
        raise ValueError("A title or pack name is invalid.") from error
    return title


def decode_text(data):
    try:
        text = data.decode("utf-16le")
    except UnicodeError as error:
        raise ValueError("Invalid text in pWiki archive.") from error
    if len(text) * 2 != len(data) or CONTROL.search(text):
        raise ValueError("Invalid text in pWiki archive.")
    return text


def read_index(stream):
    size = os.fstat(stream.fileno()).st_size
    stream.seek(0)
    if not HEADER.size < size < ARCHIVE_LIMIT:
        raise ValueError("Invalid pWiki archive size.")
    magic, version, count, data_start = HEADER.unpack(stream.read(HEADER.size))
    if magic != b"PWIK" or version not in (1, 2) or not 1 <= count <= ENTRY_LIMIT:
        raise ValueError("Unsupported pWiki archive.")
    search_count = count
    if version == 2:
        word = stream.read(UINT32.size)
        if len(word) != UINT32.size:
            raise ValueError("Truncated pWiki archive header.")
        search_count, = UINT32.unpack(word)
        if not 0 < search_count < count - 1:
            raise ValueError("Invalid pWiki pack directory.")
    if data_start != stream.tell() + ENTRY.size * count or data_start >= size:
        raise ValueError("Invalid pWiki title index.")

    offsets = []
    titles = []
    for number in range(count):
        entry = stream.read(ENTRY.size)
        if len(entry) != ENTRY.size:
            raise ValueError("Truncated pWiki title index.")
        offset, length, flags, title = ENTRY.unpack(entry)
        if (not 1 <= length <= MAX_TEXT or flags or
                (number == 0 and offset != data_start) or offset >= size or
                (offsets and not 0 < offset - offsets[-1] <= ARTICLE_LIMIT)):
            raise ValueError("Invalid pWiki title index entry.")
        titles.append(check_title(decode_text(title[:length * 2])))
        offsets.append(offset)
    if size - offsets[-1] > ARTICLE_LIMIT:
        raise ValueError("An article exceeds the size limit.")
    keys = [sort_key(title) for title in titles[:search_count]]
    if any(left >= right for left, right in zip(keys, keys[1:])):
        raise ValueError("pWiki titles are not in search order.")
    return ArchiveIndex(tuple(titles), tuple(offsets + [size]), search_count)


def records(data, target_count, *, verify_text=False):
    """Yield offsets and validated record headers for one article."""
    start = 0
    while start < len(data):
        if len(data) - start < RECORD_OVERHEAD:
            raise ValueError("Truncated article record.")
        kind, flags, length, target = RECORD.unpack_from(data, start)
        end = start + RECORD_OVERHEAD + 2 * length
        if (flags or not HEADING <= kind <= CONTINUATION or
                not 1 <= length <= MAX_TEXT or end > len(data) or
                UINT16.unpack_from(data, end - 2)[0] != end - start or
                (target != NO_LINK and (kind != LINK or target >= target_count))):
            raise ValueError("Invalid article record.")
        if verify_text:
            decode_text(data[start + RECORD.size:end - 2])
        yield start, end, kind, target
        start = end


def article_info(title, data, target_count, *, verify_text=False):
    first_heading = None
    source = len(data)
    last_heading = None
    for start, end, kind, _ in records(data, target_count, verify_text=verify_text):
        if kind != HEADING:
            continue
        if first_heading is None:
            first_heading = start
        last_heading = start
        if data[start + RECORD.size:end - 2] == SOURCE_LABEL:
            source = start
    if source != last_heading:
        source = len(data)
    # Some articles begin immediately with a heading and have no introduction.
    if not first_heading or first_heading >= source:
        return Article(title, len(data), len(data), len(data))
    return Article(title, len(data), first_heading, source)


def read_topics(stream, index):
    if index.article_count == len(index.titles):
        return (("Custom titles", tuple(range(index.article_count))),)
    directory = index.read(stream, index.article_count)
    first_topic = index.article_count + 1
    order = [target for _, _, kind, target in records(directory, len(index.titles))
             if kind == LINK]
    if (len(order) > MAX_PACKS or set(order) != set(range(first_topic, len(index.titles))) or
            len(order) != len(set(order))):
        raise ValueError("Invalid pWiki pack directory.")
    topics = []
    seen = set()
    for page in order:
        name = index.titles[page]
        data = index.read(stream, page)
        members = [target for _, _, kind, target in records(data, len(index.titles))
                   if kind == LINK]
        if (not members or any(member >= index.article_count for member in members) or
                len(set(members)) != len(members) or sort_key(name) in seen):
            raise ValueError(f"Invalid pWiki pack: {name}")
        seen.add(sort_key(name))
        topics.append((name, tuple(members)))
    return tuple(topics)


def pack_directory_url(value):
    if value is None:
        return None
    if not isinstance(value, str) or any(char.isspace() for char in value) or CONTROL.search(value):
        raise ValueError("Use an HTTP or HTTPS address for the pack folder.")
    url = urlsplit(value)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.query or url.fragment):
        raise ValueError("Use an HTTP or HTTPS address for the pack folder.")
    return value if value.endswith("/") else value + "/"


def _catalogue(data):
    if not isinstance(data, dict) or type(data.get("version")) is not int or data["version"] != 1:
        raise ValueError("Unsupported pWiki catalogue.")
    source_id, snapshot = data.get("source_id"), data.get("snapshot")
    if (not isinstance(source_id, str) or not HASH.fullmatch(source_id) or
            not isinstance(snapshot, str) or not snapshot or len(snapshot) > 200):
        raise ValueError("Invalid pWiki catalogue source.")
    rows, topics = data.get("articles"), data.get("packs")
    if (not isinstance(rows, list) or not 1 <= len(rows) <= ENTRY_LIMIT or
            not isinstance(topics, dict) or not 1 <= len(topics) <= MAX_PACKS):
        raise ValueError("Invalid pWiki catalogue contents.")
    articles = []
    last = ""
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError("Invalid catalogue article.")
        title, size, intro_end, source_start = row
        key = sort_key(check_title(title))
        if (key <= last or any(type(n) is not int for n in row[1:]) or
                not 0 < intro_end <= source_start <= size <= ARTICLE_LIMIT or
                intro_end < RECORD_OVERHEAD + 2):
            raise ValueError("Invalid catalogue article.")
        last = key
        articles.append(Article(title, size, intro_end, source_start))

    packs = {}
    names = set()
    for pack_id, details in topics.items():
        if len(pack_id) > 130 or not PACK_ID.fullmatch(pack_id) or not isinstance(details, dict):
            raise ValueError("Invalid catalogue pack ID.")
        name = check_title(details.get("name"))
        members, size, digest = (details.get(key) for key in ("articles", "size", "sha256"))
        if (sort_key(name) in names or type(size) is not int or not 1 <= size < ARCHIVE_LIMIT or
                not isinstance(digest, str) or not HASH.fullmatch(digest) or
                not isinstance(members, list) or not 1 <= len(members) <= len(articles) or
                any(type(member) is not int or not 0 <= member < len(articles) for member in members) or
                len(set(members)) != len(members)):
            raise ValueError(f"Invalid catalogue pack: {name}")
        filename = f"{pack_id}.pwpack"
        if details.get("filename") != filename:
            raise ValueError(f"Invalid catalogue filename for {name}.")
        packs[pack_id] = TopicPack(name, filename, size, digest, tuple(members))
        names.add(sort_key(name))
    return Catalogue(source_id, snapshot, tuple(articles), packs,
                     pack_directory_url(data.get("pack_base_url")))


def load_catalogue(path):
    path = Path(path)
    with path.open("rb") as stream:
        contents = stream.read(CATALOGUE_LIMIT + 1)
    if len(contents) > CATALOGUE_LIMIT:
        raise ValueError("The pWiki catalogue is too large.")
    try:
        return _catalogue(json.loads(contents))
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid pWiki catalogue JSON.") from error


def load_custom(path, mode="sections"):
    if mode not in MODES:
        raise ValueError("Custom articles need intro or sections mode.")
    path = Path(path)
    with path.open("rb") as stream:
        index = read_index(stream)
        topics = read_topics(stream, index)
        articles = []
        for article_id, title in enumerate(index.titles[:index.article_count]):
            size = index.offsets[article_id + 1] - index.offsets[article_id]
            if mode == "intro":
                data = index.read(stream, article_id)
                article = article_info(title, data, len(index.titles))
            else:
                article = Article(title, size, size, size)
            articles.append(article)
    return CustomPack(path, index, tuple(articles), topics, mode)


def plan_card(catalogue, selections, custom=None, *, custom_mode="sections"):
    """Plan the exact archive without opening any pack downloads."""
    if custom is not None and not isinstance(custom, CustomPack):
        custom = load_custom(custom, custom_mode)
    entries = {}
    topics = {}

    def add_topic(name, article_ids, articles, pack_id, sections):
        _, members = topics.setdefault(sort_key(name), (name, set()))
        for article_id in article_ids:
            article = articles[article_id]
            key = sort_key(article.title)
            members.add(key)
            chosen = entries.get(key)
            if chosen is None or (sections and not chosen.sections):
                entries[key] = Selection(article, article_id, pack_id, sections)

    for pack_id, mode in selections.items():
        if pack_id not in catalogue.packs:
            raise ValueError(f"Unknown pack: {pack_id}")
        if mode not in MODES:
            raise ValueError("Choose intro or sections for each pack.")
        topic = catalogue.packs[pack_id]
        add_topic(topic.name, topic.article_ids, catalogue.articles, pack_id, mode == "sections")
    if custom is not None:
        for name, article_ids in custom.topics:
            add_topic(name, article_ids, custom.articles, None, custom.mode == "sections")
    if not entries:
        raise ValueError("Select at least one pack.")
    if len(topics) > MAX_PACKS or len(entries) + len(topics) + 1 > ENTRY_LIMIT:
        raise ValueError("Too many articles or packs for one card.")

    ordered = tuple(entries[key] for key in sorted(entries))
    ordered_topics = tuple((name, tuple(entries[key].article.title for key in sorted(members)))
                           for name, members in topics.values())
    size = HEADER.size + UINT32.size + ENTRY.size * (len(entries) + len(topics) + 1)
    size += sum(entry.article.size if entry.sections else entry.article.intro_size for entry in ordered)
    for name, titles in ordered_topics:
        size += RECORD_OVERHEAD + 2 * len(name)
        size += sum(RECORD_OVERHEAD + 2 * len(title) for title in titles)
    if size >= ARCHIVE_LIMIT:
        raise ValueError("The collection is too large for the Windows CE reader.")
    return CardPlan(catalogue, tuple(selections), custom, ordered, ordered_topics, size)


def _bundle_manifest(source_id, pack_id):
    return {"version": 1, "source_id": source_id, "pack_id": pack_id}


def _zip_article(article_id):
    return f"articles/{article_id}"


def write_zip(zip_file, name, data):
    # A constant timestamp makes repeated exports from one archive reproducible.
    info = ZipInfo(name)
    zip_file.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=3)


def export_packs(source, output, snapshot, *, pack_base_url=None):
    """Turn a pWiki archive with a pack directory into a catalogue and topic downloads."""
    source, output = Path(source), Path(output)
    if not isinstance(snapshot, str) or not snapshot or len(snapshot) > 200:
        raise ValueError("Give the source snapshot a name up to 200 characters long.")
    pack_base_url = pack_directory_url(pack_base_url)
    if output.exists():
        raise ValueError(f"Choose a new output folder for the catalogue and packs: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as stream, TemporaryDirectory(dir=output.parent, prefix=".pwiki-") as temporary:
        staged = Path(temporary) / "packs"
        staged.mkdir()
        source_id = _stream_sha256(stream)
        index = read_index(stream)
        if index.article_count == len(index.titles):
            raise ValueError("Export needs a version 2 archive containing named packs.")
        topics = read_topics(stream, index)
        pack_info = {}
        memberships = {}
        metadata = []
        with ExitStack() as stack:
            archives = {}
            for number, (name, articles) in enumerate(topics, 1):
                pack_id = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or f"pack-{number}"
                base, suffix = pack_id, 2
                while pack_id in pack_info:
                    pack_id = f"{base}-{suffix}"
                    suffix += 1
                filename = f"{pack_id}.pwpack"
                pack_info[pack_id] = {"name": name, "filename": filename, "articles": sorted(articles)}
                archive = stack.enter_context(ZipFile(staged / filename, "w"))
                archives[pack_id] = archive
                manifest = json.dumps(_bundle_manifest(source_id, pack_id)).encode("utf-8")
                write_zip(archive, "pack.json", manifest)
                for article_id in articles:
                    memberships.setdefault(article_id, []).append(pack_id)
            for article_id, title in enumerate(index.titles[:index.article_count]):
                data = index.read(stream, article_id)
                info = article_info(title, data, len(index.titles), verify_text=True)
                metadata.append([title, info.size, info.intro_end, info.source_start])
                for pack_id in memberships.get(article_id, ()):
                    write_zip(archives[pack_id], _zip_article(article_id), data)
        for details in pack_info.values():
            path = staged / details["filename"]
            details["size"] = path.stat().st_size
            details["sha256"] = file_sha256(path)
        data = {"version": 1, "source_id": source_id, "snapshot": snapshot,
                "articles": metadata, "packs": pack_info}
        if pack_base_url:
            data["pack_base_url"] = pack_base_url
        _catalogue(data)
        (staged / CATALOGUE_NAME).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"))
                                             + "\n", encoding="utf-8")
        staged.rename(output)
    return output / CATALOGUE_NAME


def _open_bundle(stack, path, catalogue, pack_id):
    pack = catalogue.packs[pack_id]
    stream = stack.enter_context(Path(path).open("rb"))
    if os.fstat(stream.fileno()).st_size != pack.size or _stream_sha256(stream) != pack.sha256:
        raise ValueError(f"Pack download does not match the catalogue: {pack.name}")
    archive = stack.enter_context(ZipFile(stream))
    if len(archive.infolist()) != len(pack.article_ids) + 1:
        raise ValueError(f"Invalid entries in pack: {pack.name}")
    if archive.getinfo("pack.json").file_size > 1024:
        raise ValueError(f"Invalid pack manifest: {pack.name}")
    manifest = json.loads(archive.read("pack.json"))
    if manifest != _bundle_manifest(catalogue.source_id, pack_id):
        raise ValueError(f"Pack belongs to another catalogue: {pack.name}")
    return archive


def _map_payload(data, article, sections, targets, titles):
    if len(data) != article.size:
        raise ValueError(f"Unexpected article size: {article.title}")
    result = bytearray(data)
    valid_intro = article.intro_end == len(data)
    valid_source = article.source_start == len(data)
    for start, end, kind, target in records(data, len(targets), verify_text=True):
        if kind == HEADING:
            if start == article.intro_end:
                valid_intro = True
            if start == article.source_start and data[start + RECORD.size:end - 2] == SOURCE_LABEL:
                valid_source = True
        if kind == LINK:
            if target != NO_LINK:
                target = targets[target]
            else:
                label = decode_text(data[start + RECORD.size:end - 2])
                target = titles.get(sort_key(label), NO_LINK)
            UINT32.pack_into(result, start + 4, target)
    if sections:
        return result
    if not (valid_intro and valid_source):
        raise ValueError(f"Invalid introduction boundaries: {article.title}")
    return result[:article.intro_end] + result[article.source_start:]


def assemble_card(plan, bundles, output, *, progress=None):
    """Write a planned Wikipedia.pwk, keeping a destination file intact if assembly fails."""
    output = Path(output)
    if shutil.disk_usage(output.parent).free < plan.archive_size:
        raise ValueError("There is not enough free space for the new archive.")
    for pack_id in plan.pack_ids:
        if pack_id not in bundles:
            raise ValueError(f"Missing pack download: {plan.catalogue.packs[pack_id].name}")
    titles = {sort_key(entry.article.title): index for index, entry in enumerate(plan.entries)}
    count = plan.article_count + len(plan.topics) + 1
    pages = len(plan.topics) + 1
    data_start = HEADER.size + UINT32.size + ENTRY.size * count
    catalogue_targets = [titles.get(sort_key(article.title), NO_LINK)
                         for article in plan.catalogue.articles]
    # Download records use source indices. Source pack pages are never destinations
    # in Wikipedia prose, but they can be present in a hand-built source archive.
    catalogue_targets += [NO_LINK] * (len(plan.catalogue.packs) + 1)
    custom_targets = []
    if plan.custom is not None:
        custom_targets = [titles.get(sort_key(title), NO_LINK)
                          for title in plan.custom.index.titles[:plan.custom.index.article_count]]
        custom_targets += [NO_LINK] * (len(plan.custom.index.titles) - len(custom_targets))

    tmp = None
    try:
        with ExitStack() as stack:
            archives = {pack_id: _open_bundle(stack, bundles[pack_id], plan.catalogue, pack_id)
                        for pack_id in plan.pack_ids}
            custom = stack.enter_context(plan.custom.path.open("rb")) if plan.custom else None
            if custom is not None and read_index(custom) != plan.custom.index:
                raise ValueError("The custom archive changed after planning.")
            stream = stack.enter_context(NamedTemporaryFile(dir=output.parent, delete=False))
            tmp = Path(stream.name)
            stream.write(HEADER.pack(b"PWIK", 2, count, data_start))
            stream.write(UINT32.pack(plan.article_count))
            stream.seek(data_start)
            index = []

            def add_entry(title):
                index.append(ENTRY.pack(stream.tell(), len(title), 0, encode(title)))

            for position, entry in enumerate(plan.entries, 1):
                article = entry.article
                add_entry(article.title)
                if entry.pack_id is None:
                    data = plan.custom.index.read(custom, entry.source_index)
                    targets = custom_targets
                else:
                    archive = archives[entry.pack_id]
                    member = archive.getinfo(_zip_article(entry.source_index))
                    if member.file_size != article.size:
                        raise ValueError(f"Unexpected article size: {article.title}")
                    data = archive.read(member)
                    targets = catalogue_targets
                stream.write(_map_payload(data, article, entry.sections, targets, titles))
                if progress is not None:
                    progress(position, plan.article_count)

            add_entry("Packs")
            root = ({"kind": "link", "text": name, "target_page": page}
                    for page, (name, _) in enumerate(plan.topics, 1))
            write_article(stream, root, titles, pages)
            for name, members in plan.topics:
                add_entry(name)
                links = ({"kind": "link", "text": title, "target": title} for title in members)
                write_article(stream, links, titles, pages)
            if stream.tell() != plan.archive_size:
                raise ValueError("The assembled size does not match the card plan.")
            stream.seek(HEADER.size + UINT32.size)
            stream.writelines(index)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(output)
    except (BadZipFile, KeyError, RuntimeError) as error:
        raise ValueError("A pack download is incomplete or invalid.") from error
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="make downloadable packs from a .pwk")
    export.add_argument("source", type=Path)
    export.add_argument("output", type=Path)
    export.add_argument("--snapshot", required=True)
    export.add_argument("--pack-base-url", help="HTTP or HTTPS folder serving these exact packs")
    args = parser.parse_args()
    try:
        catalogue = export_packs(args.source, args.output, args.snapshot,
                                 pack_base_url=args.pack_base_url)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Could not export packs: {error}\n")
    print(f"Ready to distribute: {catalogue}")


if __name__ == "__main__":
    main()
