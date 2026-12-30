"""Read English Wikipedia articles from a local Kiwix ZIM."""

from html.parser import HTMLParser
from pathlib import PurePosixPath
import posixpath
from urllib.parse import quote, unquote, urlsplit

from pack import MAX_TEXT, clean


HOST = "en.wikipedia.org"
VIRTUAL_ROOT = "https://" + HOST + "/wiki/"
NON_ARTICLE = {
    "book", "category", "draft", "file", "help", "image", "media", "mediawiki",
    "module", "portal", "special", "talk", "template", "timedtext", "user",
    "wikipedia", "wp",
}
BLOCKS = {"p": "paragraph", "li": "list", "dt": "list", "dd": "list"}
HEADINGS = {"h2", "h3", "h4", "h5", "h6"}
VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
SKIP_TAGS = {
    "aside", "audio", "figure", "footer", "head", "header", "math", "nav",
    "noscript", "script", "style", "svg", "table", "video",
}
SKIP_CLASSES = {
    "ambox", "catlinks", "hatnote", "infobox", "metadata", "mw-editsection",
    "mw-references-wrap", "navbox", "noprint", "reference", "references",
    "reflist", "shortdescription", "sidebar", "toc",
}
END_SECTIONS = {"external links", "references", "notes", "footnotes", "bibliography"}
FORMER_TITLES = {
    "Power (political science)": "Power (social and political)",
}


def article_title(path):
    title = unquote(path).replace("_", " ").strip()
    prefix, colon, _ = title.partition(":")
    if (colon and (prefix.casefold() in NON_ARTICLE or
                   prefix.casefold().endswith(" talk"))):
        return ""
    return title


def selected_title(line):
    line = line.strip()
    if "://" not in line and not line.startswith("//"):
        return article_title(line)
    url = urlsplit(line)
    if (url.scheme in {"", "http", "https"} and url.netloc.lower() in {HOST, "en.m.wikipedia.org"}
            and url.path.startswith("/wiki/")):
        return article_title(url.path[6:])
    return ""


def link_title(href, path):
    url = urlsplit(href)
    if not url.path or url.query:
        return ""
    if url.netloc:
        if url.netloc != HOST or url.scheme not in {"", "https", "http"}:
            return ""
    elif url.scheme:
        return ""
    if url.path.startswith("/wiki/"):
        return article_title(url.path[6:])
    if url.netloc or url.path.startswith("/"):
        return ""
    name = posixpath.normpath(posixpath.join(posixpath.dirname(path), url.path))
    if name.startswith("../") or name.startswith(("I/", "J/", "M/", "-/")):
        return ""
    return article_title(name.removeprefix("A/").removesuffix(".html"))


class ArticleHTML(HTMLParser):
    def __init__(self, path, sections):
        super().__init__()
        self.path = path
        self.sections = sections
        self.records = []
        self.seen_links = set()
        self.stack = []
        self.skip = 0
        self.done = False
        self.block = None
        self.parts = []
        self.links = []

    def finish_block(self):
        if self.block is None:
            return
        text = clean("".join(self.parts))
        if self.block == "heading" and text.casefold() in END_SECTIONS:
            self.done = True
        elif text and not self.done:
            self.records.append({"kind": self.block, "text": text})
            for title in self.links:
                if title not in self.seen_links:
                    self.seen_links.add(title)
                    self.records.append({"kind": "link", "text": title[:MAX_TEXT],
                                         "target": title})
        self.block = None
        self.parts.clear()
        self.links.clear()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get("class") or "").split())
        own_skip = (tag in SKIP_TAGS or bool(SKIP_CLASSES & classes) or
                    "hidden" in attrs or attrs.get("aria-hidden") == "true" or
                    "display:none" in (attrs.get("style") or "").replace(" ", ""))
        if tag not in VOID:
            self.stack.append((tag, own_skip))
            self.skip += own_skip
        if self.skip or own_skip or self.done:
            return
        if tag in HEADINGS or tag in BLOCKS:
            self.finish_block()
            if tag in HEADINGS and not self.sections:
                self.done = True
            self.block = "heading" if tag in HEADINGS else BLOCKS[tag]
        elif tag == "a" and self.block and attrs.get("href"):
            try:
                title = link_title(attrs["href"], self.path)
            except ValueError:
                title = ""
            if title:
                self.links.append(title)
        elif tag == "br" and self.block:
            self.parts.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] != tag:
                continue
            if not self.skip and self.block and (tag in HEADINGS or tag in BLOCKS):
                self.finish_block()
            self.skip -= sum(frame[1] for frame in self.stack[index:])
            del self.stack[index:]
            break

    def handle_data(self, data):
        if self.block and not self.skip and not self.done:
            self.parts.append(data)

    def close(self):
        super().close()
        self.finish_block()


class WikipediaZim:
    def __init__(self, filename):
        from libzim.reader import Archive

        self.archive = Archive(str(filename))
        try:
            self.date = self.archive.get_metadata("Date").decode("utf-8")
        except KeyError:
            self.date = ""
        self.snapshot = PurePosixPath(filename).name
        if self.date:
            self.snapshot += f" ({self.date})"

    def find(self, title):
        stem = title.replace(" ", "_")
        entry = None
        for path in (stem, stem + ".html"):
            try:
                entry = self.archive.get_entry_by_path(path)
                break
            except KeyError:
                pass
        if entry is None:
            try:
                entry = self.archive.get_entry_by_title(title)
            except KeyError:
                former = FORMER_TITLES.get(title)
                return self.find(former) if former else None
        visited = set()
        while entry.is_redirect:
            if entry.path in visited:
                return None
            visited.add(entry.path)
            entry = entry.get_redirect_entry()
        item = entry.get_item()
        if item.mimetype.partition(";")[0] != "text/html":
            return None
        return entry.path, entry.title

    def article(self, path, title, sections):
        item = self.archive.get_entry_by_path(path).get_item()
        parsed = ArticleHTML(path, sections)
        parsed.feed(bytes(item.content).decode("utf-8", errors="replace"))
        parsed.close()
        if not parsed.records:
            return []
        source = VIRTUAL_ROOT + quote(title.replace(" ", "_"), safe="/()")
        parsed.records.extend([
            {"kind": "heading", "text": "Source"},
            {"kind": "paragraph", "text": source},
            {"kind": "paragraph", "text": f"Kiwix snapshot: {self.snapshot}"},
            {"kind": "paragraph",
             "text": "Wikipedia contributors. Text abridged by pWiki. CC BY-SA 4.0."},
            {"kind": "paragraph", "text": "https://creativecommons.org/licenses/by-sa/4.0/"},
        ])
        return parsed.records
