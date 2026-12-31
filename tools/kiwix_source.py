"""Find and cache current English Wikipedia ZIMs from Kiwix."""

from dataclasses import dataclass
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import sys
import tempfile
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


CATALOGUE = "https://opds.library.kiwix.org/catalog/v2/entries?" + urlencode(
    {"lang": "eng", "category": "wikipedia", "count": -1}
)
DOWNLOADS = "https://lb.download.kiwix.org/zim/wikipedia/"
ATOM = "{http://www.w3.org/2005/Atom}"
METALINK = "{urn:ietf:params:xml:ns:metalink}"
OPEN_ACCESS = "http://opds-spec.org/acquisition/open-access"
FILENAME = re.compile(
    r"wikipedia_en_([a-z0-9-]+)_(mini|nopic)_(\d{4}-(?:0[1-9]|1[0-2]))\.zim"
)
SHA256 = re.compile(r"[0-9a-f]{64}")
CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class KiwixSource:
    label: str
    filename: str
    size: int
    date: str
    url: str


def download_context():
    context = ssl.create_default_context()
    if hasattr(sys, "_MEIPASS"):
        # Standalone Python builds may have no system certificate paths.
        import certifi
        context.load_verify_locations(certifi.where())
    return context


def _open(url, **headers):
    return urlopen(Request(url, headers={"User-Agent": "pWiki Card Builder/1", **headers}),
                   timeout=30, context=download_context())


def _read_xml(url, limit):
    with _open(url, **{"Accept-Encoding": "gzip"}) as response:
        if response.headers.get("Content-Encoding") == "gzip":
            with gzip.GzipFile(fileobj=response) as archive:
                data = archive.read(limit + 1)
        else:
            data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Kiwix sent too much source metadata.")
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError("Kiwix sent invalid source metadata.") from error


def list_sources():
    """Return the latest edition of each English mini or nopic collection."""
    feed = _read_xml(CATALOGUE, 2 * 1024 * 1024)
    latest = {}
    for entry in feed.findall(f"{ATOM}entry"):
        title = entry.findtext(f"{ATOM}title", "").strip()
        if not title:
            continue
        for link in entry.findall(f"{ATOM}link"):
            if link.get("rel") != OPEN_ACCESS or link.get("type") != "application/x-zim":
                continue
            path = urlsplit(link.get("href", "")).path
            filename = path.rsplit("/", 1)[-1].removesuffix(".meta4")
            match = FILENAME.fullmatch(filename)
            if not match:
                continue
            try:
                size = int(link.get("length", ""))
            except ValueError:
                continue
            if size <= 0:
                continue
            collection, edition, date = match.groups()
            key = collection, edition
            if key not in latest or date > latest[key].date:
                detail = "introductions" if edition == "mini" else "no pictures"
                latest[key] = KiwixSource(
                    f"{title} ({detail})", filename, size, date, DOWNLOADS + filename
                )
    if not latest:
        raise ValueError("Kiwix did not list any English Wikipedia sources.")
    return tuple(sorted(latest.values(), key=lambda source: (source.size, source.filename)))


def _paths(source, cache):
    if not FILENAME.fullmatch(source.filename) or source.url != DOWNLOADS + source.filename:
        raise ValueError("Invalid Kiwix source.")
    archive = Path(cache).expanduser() / source.filename
    return archive, archive.with_suffix(".verified.json")


def _receipt(source, stat, digest):
    return {"url": source.url, "size": stat.st_size, "mtime_ns": stat.st_mtime_ns,
            "sha256": digest}


def is_cached(source, cache):
    """Whether this exact upstream archive is in the cache and still unchanged."""
    archive, receipt = _paths(source, cache)
    try:
        if not archive.is_file() or receipt.stat().st_size > 4096:
            return False
        saved = json.loads(receipt.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            return False
        digest = saved.get("sha256")
        return (isinstance(digest, str) and bool(SHA256.fullmatch(digest))
                and saved == _receipt(source, archive.stat(), digest))
    except (OSError, ValueError):
        return False


def _metadata(source):
    # The catalogue's length is rounded. Metalink has the exact size and checksum.
    metalink = _read_xml(source.url + ".meta4", 2 * 1024 * 1024)
    for file in metalink.findall(f"{METALINK}file"):
        if file.get("name") != source.filename:
            continue
        try:
            size = int(file.findtext(f"{METALINK}size", ""))
        except ValueError:
            break
        digest = file.findtext(f"{METALINK}hash[@type='sha-256']", "").strip().lower()
        if size > 0 and SHA256.fullmatch(digest):
            return size, digest
    raise ValueError(f"Kiwix did not provide a valid size and checksum for {source.filename}.")


def _process(stream, expected_size, progress, message, output=None):
    digest = hashlib.sha256()
    size = 0
    last_report = time.monotonic()
    if progress:
        progress(message, 0, expected_size)
    for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
        size += len(chunk)
        if size > expected_size:
            raise ValueError("The Kiwix archive is larger than its download metadata.")
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
        now = time.monotonic()
        if progress and now - last_report >= 0.25:
            progress(message, size, expected_size)
            last_report = now
    if size != expected_size:
        raise ValueError("The Kiwix archive is incomplete.")
    if progress:
        progress(message, size, expected_size)
    return digest.hexdigest()


def get_source(source, cache, progress=None):
    """Download and verify one selected ZIM, or reuse its verified cached copy."""
    archive, receipt = _paths(source, cache)
    if is_cached(source, cache):
        return archive
    if progress:
        progress(f"Checking {source.filename}…", None, None)
    size, digest = _metadata(source)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".pwiki-zim-", dir=archive.parent) as folder:
        staged = Path(folder) / source.filename
        valid = False
        if archive.is_file() and archive.stat().st_size == size:
            with archive.open("rb") as existing:
                verified_stat = os.fstat(existing.fileno())
                valid = (_process(existing, size, progress, f"Verifying {source.filename}") == digest)
        if not valid:
            if shutil.disk_usage(archive.parent).free < size:
                raise ValueError(f"There isn't enough cache space for {source.filename} ({size:,} bytes).")
            with _open(source.url) as response, staged.open("wb") as output:
                downloaded_hash = _process(response, size, progress, f"Downloading {source.filename}", output)
            if downloaded_hash != digest:
                raise ValueError(f"{source.filename} did not match Kiwix's checksum. Try downloading it again.")
            verified_stat = staged.stat()
            os.replace(staged, archive)
        staged_receipt = Path(folder) / receipt.name
        staged_receipt.write_text(json.dumps(_receipt(source, verified_stat, digest)), encoding="utf-8")
        os.replace(staged_receipt, receipt)
    return archive
