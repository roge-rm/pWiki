# pWiki

pWiki is an offline Wikipedia reader for Windows CE and Palm OS. Pick the articles you want on your computer, then copy them to a memory card.

<img src="doc/screenshots/article.png" alt="Astronomy on the HP 360LX" width="640">

[Quick start](#quick-start) · [Devices](#supported-devices) · [Make a collection](#make-a-collection) · [Set up the device](#set-up-the-device) · [Read articles](#read-articles) · [Screenshots](#screenshots) · [Build from source](#build-from-source)

## Quick start

1. Download the reader for your device from the [PDA downloads page](https://hunke.ws/pda/) and `pWiki-card-builder.zip` from [GitHub Releases](https://github.com/roge-rm/pWiki/releases/latest).
2. [Make a collection](#make-a-collection) with the card builder.
3. Copy `Wikipedia.pwk` to the top level of the card and [set up the device](#set-up-the-device).

## Supported devices

| Platform | Devices | Card |
| --- | --- | --- |
| Windows CE 2.0 (SH-3) | HP 360LX | CompactFlash |
| Palm OS 4.0 or newer with VFS | Palm TX, Palm m125, AlphaSmart Dana | SD |
| Palm OS 4.0 or newer with VFS | Sony CLIÉ SL10 and TG50 | Memory Stick |

The HP 360LX has been tested on hardware. The Palm models were tested in emulation with the same 68k build. The m125 and Dana used a 32 MiB FAT12 SD card and both CLIÉs used an original 16 MB Memory Stick.

## Make a collection

Extract `pWiki-card-builder.zip` on your computer. The builder needs Python with Tk and `libzim`. The [kit instructions](KIT.md) cover setup and terminal commands.

1. Click **Choose source…** to pick an English Wikipedia snapshot from Kiwix. The picker shows each snapshot's date and download size. Use **Use local ZIM…** if you already have one.
2. Pick a starting collection from the **Preset** dropdown, sized for cards from 16 MB to 1 GB. You can change the topics and choose **Introductions** or **Article sections** for each one. **Add title list…** adds your own list of titles or English Wikipedia URLs.
3. Choose an output folder and click **Build card**. The builder downloads the ZIM if needed, checks the card size and lists any titles it couldn't find.

<img src="doc/screenshots/card-builder-presets.png" alt="The card builder showing the card-size preset dropdown and Kiwix download size">

### Picking a source

| Kiwix source | Gives you | Size |
| --- | --- | --- |
| `mini` | Introductions | Best of Wikipedia is about 300 MB |
| `nopic` | Full article sections | All of Wikipedia can be tens of GB |

The ZIM stays on your computer in `cache/zim` inside the builder folder. Click **Refresh Kiwix sources** to check for newer snapshots, or browse the [Kiwix catalogue](https://get.kiwix.org/en/solutions/catalog/).

## Set up the device

### Windows CE

1. Copy `Wikipedia.pwk` and `pWiki.exe` to the top level of the CompactFlash card. `pWiki.exe` is in the Windows CE reader ZIP and the card builder ZIP.
2. Put the card in the HP 360LX and open **Storage Card** in **My Handheld PC**.
3. Start `pWiki.exe`, tap **Open** (or press **Ctrl+O**) and choose the `.pwk` file.

### Palm OS

1. Copy `Wikipedia.pwk` to the top level of the SD card or Memory Stick.
2. Install `pWiki.prc` in the Palm's internal memory.
3. Put the card in the Palm and open **pWiki** from **Applications**. It finds `Wikipedia.pwk` on the card by itself. Tap **Open** after swapping cards.

If Applications shows only the card, choose **All** or **Unfiled** to see the pWiki icon.

## Read articles

- Type the start of a title in **Find title** (Windows CE) or **Find** (Palm OS) and tap a match.
- **Packs** lists the topics in the collection.
- Tap a link to follow it. Links to articles that aren't in your collection still show the title.
- **Prev** and **Next** turn pages, **Back** goes to the previous article and **Find** returns to the title list.

On the Palm TX, close the input area to see more of the page. On the AlphaSmart Dana, pWiki uses the full 560 × 160 screen.

### Keyboard

| Keys | Windows CE | AlphaSmart Dana |
| --- | --- | --- |
| Up / Down | Select a title or turn pages | Select a title or turn pages |
| Fn+Up / Fn+Down | | Move a page at a time |
| Tab / Shift+Tab | Select the next or previous link | Select the next or previous link |
| Enter | Open the selected title or link | Open the selected title or link |
| Esc | Go back | Go back from an article |
| Ctrl+O | Open a collection | Open the collection on the card |
| Ctrl+F | Title list | Title list |
| Ctrl+P | Packs | Packs |

## Screenshots

| HP 360LX title list |
| --- |
| <img src="doc/screenshots/title-index.png" alt="Title list on the HP 360LX" width="640"> |

| Palm TX launcher | Palm TX title list | Palm TX article |
| --- | --- | --- |
| <img src="doc/screenshots/palm-tx-launcher.png" alt="pWiki icon in the Palm TX Applications launcher" width="200"> | <img src="doc/screenshots/palm-tx-title-list.png" alt="Title list on the Palm TX with the keyboard open" width="200"> | <img src="doc/screenshots/palm-tx-reading.png" alt="Actinium on the Palm TX with the input area closed" width="200"> |

| Palm m125 | Sony CLIÉ SL10 | Sony CLIÉ TG50 |
| --- | --- | --- |
| <img src="doc/screenshots/palm-m125-launcher.png" alt="Monochrome pWiki launcher icon on the Palm m125" width="160"> | <img src="doc/screenshots/palm-sl10-radium.png" alt="Radium on the Sony CLIÉ SL10" width="160"> | <img src="doc/screenshots/palm-tg50-chemical-elements.png" alt="Chemical elements on the Sony CLIÉ TG50" width="160"> |

| AlphaSmart Dana with a link selected |
| --- |
| <img src="doc/screenshots/palm-dana-keyboard.png" alt="The Radium link selected on the full-width AlphaSmart Dana display" width="560"> |

## Build from source

Builds go to `/srv/debug/pWiki`. Set `BUILD_ROOT` in Make to use another folder.

### Windows CE reader

Use Wine with the WCE200 SH-3 tools from eMbedded Visual Tools 3.0 and the H/PC 2000 SDK. The Makefile looks for the compiler in `C:\evc3\cd1\WCE\WCE200\BIN` and the SDK headers in `C:\evc3\cd2\HPC30SDK\INCLUDE`. Python 3 with Pillow builds the icon resource.

```sh
make CE_PREFIX=/path/to/wine-prefix check-ce
```

The Wine prefix defaults to `build/wine-evc3` and the build goes to `/srv/debug/pWiki/ce`. To check an existing build against the Windows CE 2.0 SH-3 target and the HP 360LX COREDLL imports, run:

```sh
python3 tools/check_ce.py /path/to/pWiki.exe
```

### Palm OS reader

Use `m68k-palmos-gcc`, `pilrc`, `build-prc` and a Palm OS SDK with `sdk-4/include`. The SDK path defaults to `build/palm-os-sdk`.

```sh
make PALMSDK=/path/to/palm-os-sdk palm
```

This makes `/srv/debug/pWiki/palm/pWiki.prc`.

### Sample collection

`make sample` builds `/srv/debug/pWiki/ce/sample.pwk`, which works on either platform. Copy it to the card, search for `che` and open *Chemical elements*. Its last page ends at Fermium.

### Card builder kit

Build the Windows CE reader first, then run:

```sh
python3 tools/package_kit.py
```

This makes `/srv/debug/pWiki/tools-kit/pWiki-card-builder.zip` with the builder, title lists and the Windows CE reader. Use `--exe` for a different reader build or `--output` for a different folder.

### Build a card from the command line

You need Python with `libzim` and a local English Wikipedia ZIM. A `nopic` or `maxi` ZIM keeps article sections and a `mini` ZIM has introductions.

Make a UTF-8 text file with one title or English Wikipedia URL per line. Blank lines and lines starting with `#` are skipped. `--exe` takes `pWiki.exe` from the kit or your own Windows CE build.

```sh
python3 tools/build_card.py /path/to/wikipedia_en_all_nopic.zim \
    --vital sections --pack Astronomy intro astronomy.txt \
    --exe /path/to/pWiki.exe --output ./pWiki-card
```

- Give each pack a name and `intro` for introductions or `sections` for all sections. Add more with another `--pack`, or leave out `--vital` to use only your own lists.
- Packs that overlap share one copy of the article. If either pack asks for sections, both get the article with sections.
- `--card /path/to/mounted/card` checks the card's free space.

The script writes `Wikipedia.pwk` and copies `pWiki.exe` to the output folder.

The bundled [Vital 1,000 list](packs/vital-1000.txt) has 999 titles from [Wikipedia's Level 3 list at revision 1392358036](https://en.wikipedia.org/w/index.php?oldid=1392358036). The builder tries known former titles when one is missing from the snapshot. Articles keep their source URL, snapshot name and licence notice.

### Pack a JSON collection

```sh
python3 tools/pack.py articles.json Wikipedia.pwk
```

builds a card file from JSON. [The archive format](FORMAT.md) describes the input fields and binary layout. The readers use the device's built-in fonts, so some characters show as `?`.
