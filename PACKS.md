# Legacy pWiki packs

The current [card builder](KIT.md) reads Kiwix ZIMs and builds collections locally. These commands are for exporting or assembling the previous `.pwpack` format.

Start with a version 2 [pWiki archive](FORMAT.md) that has named packs. Export it with the snapshot name shown on its article source pages.

```sh
python3 tools/card_packs.py export Wikipedia.pwk packs --snapshot wikipedia_en_all_nopic_2026-06.zim
```

Keep `catalogue.json` beside the `.pwpack` downloads. For a local build, put the catalogue and only the packs you want in one folder. The catalogue lets the builder show a card size before it has any of the downloads.

Export each catalogue into a new folder. This keeps the old catalogue and its packs available while the next export is running.

## Catalogue version 1

- `source_id` is the SHA-256 of the source `Wikipedia.pwk`.
- `snapshot` is the display name of the Wikipedia snapshot.
- `articles` holds rows of `[title, size, intro_end, source_start]` in the same order as the search index of the source. Sizes and offsets are in bytes relative to the start of each article. An introduction uses bytes up to `intro_end`, followed by bytes from `source_start` to the end. The latter can include the original source and licence notice. For an article without a distinct introduction, both offsets equal its size.
- `packs` maps topic IDs to their `name`, `filename`, download `size`, download `sha256` and `articles`. The last field lists article indices in the source archive. Filenames are the topic ID with a `.pwpack` extension. The builder checks the downloaded size and SHA-256 before reading a pack.

A `.pwpack` is a ZIP with a `pack.json` file containing `version`, `source_id` and `pack_id`. Each `articles/<index>` entry holds the original pWiki article records, with link targets still referring to the source index. The archive does not need to be unpacked.

## Assembly

The desktop builder writes a version 2 archive with one title index and a Packs page. It stores an article once across all the selected packs and keeps the sections if any selection asks for them. It uses title order to assign new link targets, so a link to an article in another downloaded pack opens when both packs are selected. Links to omitted articles still show the label.

A custom archive built from a local ZIM may contain one plain title list or named packs. It joins the same title index using the reader's title matching rules. A link with a missing target can open from a matching title in the combined collection when its label is that title.
