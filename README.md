# pWiki

pWiki is an offline Wikipedia reader for Windows CE and Palm OS. Pick the articles you want on your computer, then copy them to a memory card.

<img src="doc/screenshots/article.png" alt="Astronomy on the HP 360LX" width="640">

## Supported devices

| Platform | Devices | Card |
| --- | --- | --- |
| Windows CE 2.0 (SH-3) | HP 360LX | CompactFlash |
| Palm OS 4.0 or newer with VFS | Palm TX, Palm m125, AlphaSmart Dana | SD |
| Palm OS 4.0 or newer with VFS | Sony CLIÉ SL10 and TG50 | Memory Stick |

The HP 360LX has been tested on hardware. The Palm models listed here were tested in emulation with the same 68k build. The m125 and Dana used a 32 MiB FAT12 SD card. Both CLIÉs used an original 16 MB Memory Stick.

Get the reader, sample collection, ready-to-copy cards or desktop picker from [GitHub Releases](https://github.com/roge-rm/pWiki/releases/latest).

## Load a CompactFlash card on the HP 360LX

Download one of the ready-to-copy ZIPs. Both include article sections. If you're working from a checkout, see [Make the download kit](#make-the-download-kit).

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

## Load a card on Palm OS

1. Install `pWiki.prc` in the Palm's internal memory.
2. Copy `Wikipedia.pwk` to the top level of the card. Use the archive from a ready-to-copy ZIP if it fits your card, or build one with the desktop picker. To try the sample, copy `sample.pwk` to the top level.
3. Eject the card from your computer, put it in the Palm and open **pWiki** from **Applications**.

If Applications is showing the card, choose **All** or **Unfiled** to see the pWiki icon.

Type the start of a title in **Find** and tap an article. Use **Packs** to browse the topics. Tap a link to follow it. Use **Prev** and **Next** to move through the article, **Back** to go back and **Find** to return to the title list. The TX can close its input area to show more of the page.

<img src="doc/screenshots/palm-tx-launcher.png" alt="pWiki icon in the Palm TX Applications launcher" width="200"> <img src="doc/screenshots/palm-tx-search.png" alt="Title search on the Palm TX" width="200"> <img src="doc/screenshots/palm-tx-article.png" alt="Astronomy on the Palm TX with the input area closed" width="200">

<img src="doc/screenshots/palm-m125-launcher.png" alt="Monochrome pWiki launcher icon on the Palm m125" width="160"> <img src="doc/screenshots/palm-sl10-article.png" alt="Radium on the Sony CLIÉ SL10" width="160"> <img src="doc/screenshots/palm-tg50-article.png" alt="Chemical elements on the Sony CLIÉ TG50" width="160">

On the AlphaSmart Dana, pWiki uses the square area in the centre of the screen.

<img src="doc/screenshots/palm-dana-article.png" alt="Actinium on the AlphaSmart Dana" width="560">

The Palm reader uses the built-in fonts. Some characters appear as `?`.

## Choose what goes on the card

Extract `pWiki-card-builder.zip` on your computer. The builder needs Python 3.9 or newer with Tk. On Windows, open `Open card builder.cmd`. On Linux or macOS, run `python3 tools/card_picker.py` from the extracted folder.

1. Download the topic packs you want. Put those `.pwpack` files beside `catalogue.json`. If the catalogue is in a different folder, use **Choose catalogue…** to open it.
2. Pick a preset or tick the topic packs you want. Choose **Introductions** or **Article sections** for each pack. The builder counts an article once if it's in several packs.
3. Use **Browse…** to choose the card or an output folder. Check **Card files** and **Free on destination**.
4. Click **Build card**. If you chose an output folder, copy `Wikipedia.pwk` to the card. On the HP 360LX, copy `pWiki.exe` as well.

![The card builder showing topic packs and the space needed for the selected preset](doc/screenshots/card-builder.png)

Use **Add title list…** to add articles from a local English Wikipedia ZIM. Give it a UTF-8 file with one title or Wikipedia URL per line. This needs Python's `libzim` package. Run `python3 tools/card_builder.py` for the terminal picker. See the [kit instructions](KIT.md).

## Build the reader and sample

Use Wine with the WCE200 SH-3 tools from eMbedded Visual Tools 3.0 and the H/PC 2000 SDK. The Makefile looks for the compiler in `C:\evc3\cd1\WCE\WCE200\BIN` and the SDK headers in `C:\evc3\cd2\HPC30SDK\INCLUDE`. Python 3 with Pillow builds the icon resource.

```sh
make CE_PREFIX=/path/to/wine-prefix check-ce sample
```

The Wine prefix defaults to `build/wine-evc3`. Builds go to `/srv/debug/pWiki/ce`. Set `BUILD_ROOT` in Make to use another directory.

To check an existing build with Python 3, run `python3 tools/check_ce.py /path/to/pWiki.exe`. It checks the Windows CE 2.0 SH-3 target and the COREDLL ordinal imports against the bundled HP 360LX reference.

The sample has 101 linked articles about the first 100 chemical elements, including a guide that spans several pages. Copy `pWiki.exe` and `sample.pwk` from the build folder. Open `sample.pwk` in pWiki. Search for `che` and open *Chemical elements*. Its final page ends at Fermium.

The reader uses the device’s installed font. The packer replaces characters outside the Basic Multilingual Plane with `?`.

### Build the Palm OS reader

Use `m68k-palmos-gcc`, `pilrc`, `build-prc` and a Palm OS SDK with `sdk-4/include`. The SDK path defaults to `build/palm-os-sdk`.

```sh
make PALMSDK=/path/to/palm-os-sdk palm
```

The build makes `/srv/debug/pWiki/palm/pWiki.prc`.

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
