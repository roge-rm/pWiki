#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import struct
import tempfile
import unicodedata


HEADER = struct.Struct("<4sIII")
ENTRY = struct.Struct("<IHH240s8x")
RECORD = struct.Struct("<BBHI")
MAX_TEXT = 120
NO_LINK = 0xFFFFFFFF
KINDS = {"heading": 1, "paragraph": 2, "list": 3, "link": 4}
ASCII_FOLD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def sort_key(title):
    return title.translate(ASCII_FOLD)


def clean(text):
    text = unicodedata.normalize("NFC", text)
    # The CE 2.0 renderer uses UCS-2 and the device's installed font.
    text = "".join(character if ord(character) <= 0xFFFF else "?"
                   for character in text)
    return " ".join(text.split())


def encode(text):
    if any(ord(character) < 32 for character in text):
        raise ValueError("article text contains a control character")
    return text.encode("utf-16le")


def chunks(text):
    while len(text) > MAX_TEXT:
        split = text.rfind(" ", 0, MAX_TEXT + 1)
        if split <= 0:
            split = MAX_TEXT
        yield text[:split]
        text = text[split:].lstrip()
    if text:
        yield text


def write_article(output, records, titles, page_count):
    start = output.tell()
    for record in records:
        name = record["kind"]
        kind = KINDS[name]
        text = clean(record["text"])
        target = NO_LINK
        if name == "link":
            if "target_page" in record:
                page = record["target_page"]
                if not isinstance(page, int) or not 0 <= page < page_count:
                    raise ValueError("invalid pack page")
                target = len(titles) + page
            else:
                target = titles.get(sort_key(clean(record["target"])), NO_LINK)
            if len(text) > MAX_TEXT:
                raise ValueError("link label exceeds 120 characters")
        for piece in chunks(text):
            encoded = encode(piece)
            output.write(RECORD.pack(kind, 0, len(piece), target))
            output.write(encoded)
            output.write(struct.pack("<H", RECORD.size + len(encoded) + 2))
            kind = 5
    if start == output.tell():
        raise ValueError("empty article")


def pack(articles, path, pages=()):
    ordered = sorted(((clean(article["title"]), article["records"])
                      for article in articles), key=lambda item: sort_key(item[0]))
    titles = {sort_key(title): index for index, (title, _) in enumerate(ordered)}
    if not ordered or len(titles) != len(ordered):
        raise ValueError("collection must have articles with unique titles")
    ordered.extend((clean(page["title"]), page["records"]) for page in pages)
    if any(not title or len(title) > MAX_TEXT for title, _ in ordered):
        raise ValueError("titles must contain 1 to 120 characters")

    header = HEADER.pack(b"PWIK", 2 if pages else 1, len(ordered),
                         HEADER.size + (4 if pages else 0) + ENTRY.size * len(ordered))
    if pages:
        header += struct.pack("<I", len(titles))
    data_start = len(header) + ENTRY.size * len(ordered)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temp = Path(output.name)
        try:
            output.write(header)
            output.seek(data_start)
            entries = []
            for title, records in ordered:
                entries.append(ENTRY.pack(output.tell(), len(title), 0, encode(title)))
                write_article(output, records, titles, len(pages))
            if output.tell() >= 0x80000000:
                raise ValueError("collection is too large for the Windows CE reader")
            output.seek(len(header))
            output.writelines(entries)
            output.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Pack a JSON article collection for pWiki.")
    parser.add_argument("articles", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        pack(json.loads(args.articles.read_text(encoding="utf-8")), args.archive)
    except (KeyError, OSError, TypeError, ValueError, struct.error) as error:
        parser.exit(1, f"Could not build collection: {error}\n")


if __name__ == "__main__":
    main()
