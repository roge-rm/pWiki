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

Get the readers and starter ZIPs from the [PDA downloads page](https://hunke.ws/pda/). The larger collections and desktop card builder are on [GitHub Releases](https://github.com/roge-rm/pWiki/releases/latest).

## Prepare a card

Use CompactFlash, SD or Memory Stick as listed above. Put the card in your computer and choose a collection.

| Download | What goes on the card | Articles | Collection size |
| --- | --- | ---: | ---: |
| Starter ZIP for your platform | `sample.pwk` | 101 | 65 KiB |
| `pWiki-128MB.zip` | `Wikipedia.pwk` | 1,001 | 116.5 MB |
| `pWiki-1GB.zip` | `Wikipedia.pwk` | 10,000 | 881.1 MB |

Copy the `.pwk` file to the top level of the card. Either Wikipedia ZIP works on both platforms if the collection fits on a card your device can read. Use the sample or [make a smaller collection](#make-your-own-collection) for a card with less room.

### Windows CE

Copy `pWiki.exe` to the card as well. It's in the Windows CE starter ZIP and both ready-to-copy Wikipedia ZIPs. Eject the card and put it in the HP 360LX. Open **Storage Card** in **My Handheld PC** and start `pWiki.exe`. Tap **Open** or press **Ctrl+O** and choose the `.pwk` file.

### Palm OS

**Palm reader + sample** is a ZIP with `pWiki.prc` and `sample.pwk`. **Palm reader only** is the same PRC by itself. Use it if you already have a collection or are making one with the desktop builder.

Install the PRC in the Palm's internal memory. Eject the card from your computer, put it in the Palm and open **pWiki** from **Applications**. pWiki looks for `Wikipedia.pwk` or `sample.pwk` on the card. Tap **Open** after swapping cards. If Applications shows only the card, choose **All** or **Unfiled** to see the pWiki icon.

## Read articles

Type the start of a title in **Find title** on Windows CE or **Find** on Palm OS. Tap a match to read it. Use **Packs** to browse the topics in a collection.

Tap a link to follow it. A link to an article outside your collection still shows the title. Use **Prev** and **Next** to page through the article, **Back** to return to the previous article and **Find** to return to the title list.

On Windows CE, use **Up** and **Down** to select a title or turn pages. Press **Enter** to open the selection. In an article, use **Tab** or **Shift+Tab** to select a link. **Esc** goes back, **Ctrl+F** opens the title list and **Ctrl+P** opens Packs.

On the Palm TX, close the input area to see more of the page. On the AlphaSmart Dana, pWiki uses the full 560 × 160 screen.

![Title list on the HP 360LX](doc/screenshots/title-index.png)

<img src="doc/screenshots/palm-tx-launcher.png" alt="pWiki icon in the Palm TX Applications launcher" width="200"> <img src="doc/screenshots/palm-tx-title-list.png" alt="Title list on the Palm TX with the keyboard open" width="200"> <img src="doc/screenshots/palm-tx-reading.png" alt="Actinium on the Palm TX with the input area closed" width="200">

<img src="doc/screenshots/palm-m125-launcher.png" alt="Monochrome pWiki launcher icon on the Palm m125" width="160"> <img src="doc/screenshots/palm-sl10-radium.png" alt="Radium on the Sony CLIÉ SL10" width="160"> <img src="doc/screenshots/palm-tg50-chemical-elements.png" alt="Chemical elements on the Sony CLIÉ TG50" width="160">

<img src="doc/screenshots/palm-dana-wide.png" alt="Chemical elements on the AlphaSmart Dana" width="560">

## Make your own collection

Extract `pWiki-card-builder.zip` on your computer. The builder needs Python 3.9 or newer with Tk. On Windows, open `Open card builder.cmd`. On Linux or macOS, run `python3 tools/card_picker.py` from the extracted folder.

1. Pick a preset or tick the packs you want. Choose **Introductions** or **Article sections** for each pack. The builder counts an article once if it's in several packs.
2. Use **Browse…** to choose an output folder. Compare **Card files** with the free space on your card. To build directly to a mounted card of another size, choose **Use destination** under **Card capacity** and select the card.
3. Click **Build card**. If the catalogue includes a download address, the builder gets the selected packs. The extracted builder keeps them in its own `cache/packs` folder and reuses them on later builds.
4. If you built to a folder, copy `Wikipedia.pwk` to the top level of the card. Copy `pWiki.exe` as well for Windows CE. Install the Palm PRC separately.

For offline use or a catalogue without a download address, put the `.pwpack` files beside `catalogue.json`. Use **Choose catalogue…** to open a different catalogue file or URL.

![The card builder showing selected packs, card size and download size](doc/screenshots/card-builder-downloads.png)

Use **Add title list…** to add articles from a local English Wikipedia ZIM. Give it a UTF-8 file with one title or Wikipedia URL per line. This needs Python's `libzim` package. Run `python3 tools/card_builder.py` for the terminal picker. See the [kit instructions](KIT.md).

## Build from source

### Windows CE

Use Wine with the WCE200 SH-3 tools from eMbedded Visual Tools 3.0 and the H/PC 2000 SDK. The Makefile looks for the compiler in `C:\evc3\cd1\WCE\WCE200\BIN` and the SDK headers in `C:\evc3\cd2\HPC30SDK\INCLUDE`. Python 3 with Pillow builds the icon resource.

```sh
make CE_PREFIX=/path/to/wine-prefix check-ce
```

The Wine prefix defaults to `build/wine-evc3`. Builds go to `/srv/debug/pWiki/ce`. Set `BUILD_ROOT` in Make to use another directory.

To check an existing build with Python 3, run `python3 tools/check_ce.py /path/to/pWiki.exe`. It checks the Windows CE 2.0 SH-3 target and the COREDLL ordinal imports against the bundled HP 360LX reference.

### Palm OS

Use `m68k-palmos-gcc`, `pilrc`, `build-prc` and a Palm OS SDK with `sdk-4/include`. The SDK path defaults to `build/palm-os-sdk`.

```sh
make PALMSDK=/path/to/palm-os-sdk palm
```

The build makes `/srv/debug/pWiki/palm/pWiki.prc`.

### Sample collection

Run `make sample` to build `/srv/debug/pWiki/ce/sample.pwk` for either platform. Copy it to the card. Search for `che` and open *Chemical elements*. Its final page ends at Fermium.

## Make the download kit

Prepare a download folder from the checked card builds:

```sh
heavy build python3 tools/package_kit.py
```

This creates the desktop kit, the 128 MB and 1 GB card ZIPs, and the separate topic packs in `/srv/debug/pWiki/downloads`. Use `--output` for a different download folder.

To make the builder download packs automatically, pass `--pack-base-url` with the address where the matching `.pwpack` files will be hosted. For packs on GitHub, use the URL for the specific release, such as `https://github.com/roge-rm/pWiki/releases/download/v0.6.0/`.

## Build a Wikipedia card from a ZIM

Use Python 3.9 or newer with the `libzim` package and a local English Wikipedia ZIM. Pick a Kiwix `nopic` or `maxi` ZIM to keep article sections. A `mini` ZIM has introductions.

Make a UTF-8 text file with one title or English Wikipedia article URL per line. Lines starting with `#` and blank lines are ignored. Use `pWiki.exe` from the desktop kit or a Windows CE build as the script’s `--exe` input.

```sh
python3 tools/build_card.py /path/to/wikipedia_en_all_nopic.zim \
    --vital sections --pack Astronomy intro astronomy.txt \
    --exe /path/to/pWiki.exe --output ./pWiki-card
```

Give each pack a name and choose `intro` for introductions or `sections` for all available sections. Add more packs with another `--pack` or leave out `--vital` to use just your own lists. Overlapping selections share one article. If either pack asks for sections, both open the same article with sections.

The bundled [Vital 1,000 list](packs/vital-1000.txt) contains 999 titles from [Wikipedia's Level 3 list at revision 1392358036](https://en.wikipedia.org/w/index.php?oldid=1392358036). The builder checks known former titles when a title is missing from the snapshot and reports any titles it could not include. Articles keep their source URL, snapshot name and licence notice.

The script writes `Wikipedia.pwk` and copies `pWiki.exe` to the output folder. Copy the collection to the top level of the card. For Windows CE, copy the executable as well. Use `--card /path/to/mounted/card` to check the card’s available space.

## Pack a JSON collection

`python3 tools/pack.py articles.json Wikipedia.pwk` builds a card file from JSON. See [the archive format](FORMAT.md) for the input fields and binary layout. The readers use the device’s built-in fonts, so some characters appear as `?`.
