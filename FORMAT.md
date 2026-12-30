# pWiki archive format

The desktop packer accepts a JSON array of articles. Each article has a `title` and a `records` array. A record has `kind` and `text`. The kinds are `heading`, `paragraph`, `list` and `link`. A link also has a `target` with the destination title. It can point to a title outside the collection.

```json
[
  {
    "title": "Copper",
    "records": [
      {"kind": "paragraph", "text": "Copper is a chemical element."},
      {"kind": "link", "text": "See also Silver", "target": "Silver"}
    ]
  }
]
```

The archive uses little-endian integers and 16-bit Unicode code units without surrogate pairs. Text is NFC-normalised by the packer. Title and link matching fold ASCII capitals and compare all other characters by code unit. An archive must have at least one article.

## Header

| Offset | Size | Field |
|---|---:|---|
| 0 | 4 | Magic bytes `PWIK` |
| 4 | 4 | Version, 1 or 2 |
| 8 | 4 | Article count |
| 12 | 4 | Byte offset of article data |
| 16 | 4 | Version 2 only. Searchable article count, greater than zero and less than total count |

In version 2 the pack directory follows the searchable articles. The first entry after them is the packs page and links to individual pack pages. Pack pages link to articles using the same records as article links. These pages have index entries and data like articles and retain the order supplied by the builder. Title search uses only the searchable entries. A version 1 archive has no pack directory and all articles are searchable.

## Title index

The title index starts at byte 16 in version 1 and at byte 20 in version 2. Each entry is 256 bytes. Searchable entries are sorted by the folded title and their titles are unique under that comparison. Articles and pack pages are stored in index order. The next entry’s data offset gives the end of an article. The last article ends at EOF.

| Entry offset | Size | Field |
|---|---:|---|
| 0 | 4 | Article start offset from the beginning of the file |
| 4 | 2 | Title length in code units, 1 to 120 |
| 6 | 2 | Reserved, zero |
| 8 | 240 | Title followed by zero padding |
| 248 | 8 | Reserved, zero |

## Article records

Articles are consecutive records. A record can be read independently from its offset. The trailing length lets the reader step backwards without scanning from the start of the article.

| Record offset | Size | Field |
|---|---:|---|
| 0 | 1 | Kind. Heading 1, paragraph 2, list item 3, link 4, continuation 5 |
| 1 | 1 | Reserved, zero |
| 2 | 2 | Text length in code units, 1 to 120 |
| 4 | 4 | Zero-based destination index for links. `0xffffffff` for an absent destination or other kind |
| 8 | 2 × text length | Display text |
| After text | 2 | Total record size in bytes, including this field |

Paragraphs, headings and list items longer than 120 code units are split into continuation records. Link labels must fit in one record. The CE reader accepts files under 2 GiB. It reads the title index and article records from the card as needed.

## Palm internal memory

`Wikipedia.pdb` is a Palm record database named `pWiki Wikipedia` with type `PWIK` and creator `pWik`. The database header and record offsets use big-endian integers. Concatenating the records in order gives the original little-endian `.pwk` file. Each record holds 32,768 bytes except the last, which holds 1 to 32,768 bytes. Index entries and article data can cross record boundaries.
