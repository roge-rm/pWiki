# pWiki

pWiki is an offline Wikipedia reader for the HP 360LX. Pick the articles you want on your computer, then copy them to a CompactFlash card. You can look up titles and follow links with the keyboard or stylus.

## Load a card

Open `index.html` in the download folder. The two ready-to-copy ZIPs include article sections. If you're working from a checkout, see [Make the download kit](#make-the-download-kit).

| Card | Articles | Files on the card |
| --- | ---: | ---: |
| 128 MB (`pWiki-128MB.zip`) | 1,001 | 116.5 MB |
| 1 GB (`pWiki-1GB.zip`) | 10,000 | 881.1 MB |

1. Put the CompactFlash card in your computer's card reader.
2. Open the ZIP and copy `pWiki.exe` and `Wikipedia.pwk` to the card.
3. Eject the card and put it in the HP 360LX.
4. Open **Storage Card** in **My Handheld PC** and start `pWiki.exe`.
5. Tap **Open** or press **Ctrl+O**. Open `Wikipedia.pwk` from **Storage Card**.

## Find and read an article

Type the start of a title in **Find title**. Tap a match, or select it with **Up** or **Down** and press **Enter**. Use **Packs** or **Ctrl+P** to browse the topics on the card.

![pWiki title index with an article selected](doc/screenshots/title-index.png)

| To do this | Use this |
| --- | --- |
| Move through an article | **Prev** or **Next**, or **Up** and **Down** |
| Open a link | Tap it, or select it with **Tab** or **Shift+Tab** and press **Enter** |
| Go back | **Back** or **Esc** |
| Return to the title list | **Find** or **Ctrl+F** |

A link to an article outside your collection still shows the title.

![The Zinc article with a link selected](doc/screenshots/article.png)

## Choose what goes on the card

Extract `pWiki-card-builder.zip` on your computer. The builder needs Python 3.9 or newer with Tk. On Windows, open `Open card builder.cmd`. On Linux or macOS, run `python3 tools/card_picker.py` from the extracted folder.

1. Get the topic packs you want from the download index. Put those `.pwpack` files beside `catalogue.json`. If the catalogue is in a different folder, use **Choose catalogue…** to open it.
2. Pick a preset or tick the topic packs you want. Choose **Introductions** or **Article sections** for each pack. The builder counts an article once if it's in several packs.
3. Use **Browse…** to choose the card or an output folder. Check **Card files** and **Free on destination**.
4. Click **Build card**. If you chose an output folder, copy the two files it made to the card.

![The card builder showing topic packs and the space needed for the selected preset](doc/screenshots/card-builder.png)

Use **Add title list…** to add articles from a local English Wikipedia ZIM. Give it a UTF-8 file with one title or Wikipedia URL per line. This needs Python's `libzim` package. Run `python3 tools/card_builder.py` for the terminal picker. See the [kit instructions](KIT.md).

## Build the reader and sample

Use the WCE200 SH-3 tools from eMbedded Visual Tools 3.0 and the H/PC 2000 SDK under Wine. Python 3 with Pillow builds the icon resource. The Makefile uses the existing pMail Wine prefix by default. Set `CE_PREFIX` if yours is elsewhere.

```sh
heavy build make check-ce sample
```

Builds go to `/srv/debug/pWiki/ce`. Set `BUILD_ROOT` in Make to use another directory.

The check uses pWhelk’s PE checker and pMail’s 360LX ROM export list. It expects both checkouts next to pWiki. Set `CE_PE_CHECK` and `CE_ROM_EXPORTS` if they are elsewhere.

The sample has 101 linked articles about the first 100 chemical elements, including a guide that spans several pages. Copy `pWiki.exe` and `sample.pwk` from the build folder. Open `sample.pwk` in pWiki. Search for `che` and open *Chemical elements*. Its final page ends at Fermium.

The reader uses the device’s installed font. The packer replaces characters outside the Basic Multilingual Plane with `?`.

## Make the download kit

Prepare a download folder from the checked card builds:

```sh
heavy build python3 tools/package_kit.py
```

This creates the desktop kit, the 128 MB and 1 GB card ZIPs, and the separate topic packs in `/srv/debug/pWiki/downloads`. Use `--output` for a different download folder.

## Build a Wikipedia card from a ZIM

Use Python 3.9 or newer with the `libzim` package and a local English Wikipedia ZIM. Pick a Kiwix `nopic` or `maxi` ZIM to keep article sections. A `mini` ZIM has introductions.

Make a UTF-8 text file with one title or English Wikipedia article URL per line. Lines starting with `#` and blank lines are ignored. Build the reader first, then run:

```sh
python3 tools/build_card.py /path/to/wikipedia_en_all_nopic.zim \
    --vital sections --pack Astronomy intro astronomy.txt \
    --card /path/to/mounted/card
```

Give each pack a name and choose `intro` for introductions or `sections` for all available sections. Add more packs with another `--pack` or leave out `--vital` to use just your own lists. Overlapping selections share one article. If either pack asks for sections, both open the same article with sections.

The bundled [Vital 1,000 list](packs/vital-1000.txt) contains 999 titles from [Wikipedia's Level 3 list at revision 1392358036](https://en.wikipedia.org/w/index.php?oldid=1392358036). The builder checks known former titles when a title is missing from the snapshot and reports any titles it could not include. Articles keep their source URL, snapshot name and licence notice.

The builder makes `/srv/debug/pWiki/card/pWiki.exe` and `/srv/debug/pWiki/card/Wikipedia.pwk`. Use `--output` to put them elsewhere and `--exe` if you built the reader in a different directory. `--card` is optional and checks free space at the mounted card path. After a successful build, copy the two files to your card and use **Open** or **Ctrl+O** to open `Wikipedia.pwk`. Use **Packs** or **Ctrl+P** to browse the packs, or type a title to search the whole collection. A link to an article outside your collection still shows the title.

## Pack a JSON collection

`python3 tools/pack.py articles.json collection.pwk` builds a card file from JSON. See [the archive format](FORMAT.md) for the input fields and binary layout.
