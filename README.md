# pWiki

pWiki is an offline Wikipedia reader for Windows CE, Windows Mobile and Palm OS. Pick articles on your computer and put them on a card or in your Palm's internal memory.

<img src="doc/screenshots/article.png" alt="Astronomy on the HP 360LX" width="640">

[Quick start](#quick-start) · [Devices](#supported-devices) · [Make a collection](#make-a-collection) · [Set up the device](#set-up-the-device) · [Read articles](#read-articles) · [Screenshots](#screenshots) · [Build from source](#build-from-source)

## Quick start

1. [Open the desktop test build](KIT.md#open-the-desktop-builder) for your computer. All four readers are included.
2. [Make a collection](#make-a-collection) with the card builder.
3. [Set up the device](#set-up-the-device) with the files for your model.

The four-step builder is on the `desktop-builder` branch. The [published 0.8.0 kit](https://github.com/roge-rm/pWiki/releases/download/v0.8.0/pWiki-card-builder.zip) uses Python and has [its own instructions](https://github.com/roge-rm/pWiki/blob/v0.8.0/KIT.md).

If you already have a collection, get just the reader from [GitHub Releases](https://github.com/roge-rm/pWiki/releases/latest) or the [PDA downloads page](https://hunke.ws/pda/#pwiki).

## Supported devices

| Device | Platform and models | Storage | Reader download |
| --- | --- | --- | --- |
| HP 360LX | Windows CE 2.0 on SH-3 | CompactFlash | `pWiki-0.8.0-ce-sh3.zip` |
| Jornada 720/728/820 | Windows CE 2.11 or 3.0 on StrongARM, including Handheld PC 2000 | CompactFlash | `pWiki-0.8.0-hpc-arm.zip` |
| Windows Mobile | Windows Mobile 2003 through 6.5 on ARM touchscreen devices, including Pocket PCs | Card or internal storage | `pWiki-0.8.0-winmobile-arm.zip` |
| Palm internal | Palm OS 3.5 or newer with 68k support, including the Palm IIIxe | Internal memory | `pWiki.prc` |
| Palm card | Palm OS 3.5 or newer with VFS, including the Palm TX, Palm m125 and AlphaSmart Dana | SD | `pWiki.prc` |
| Palm card | Sony CLIÉ SL10 and TG50 with VFS | Memory Stick | `pWiki.prc` |

Version 0.8.0 was tested in [Frond](https://github.com/roge-rm/frond) on the HP 360LX, Jornada 720 and 820, Pocket PC 2003 SE, Windows Mobile 5, Windows Mobile 6.5 Professional, Palm IIIxe, Sony CLIÉ TG50, Palm TX and AlphaSmart Dana. The IIIxe and TG50 used collections installed directly in internal memory with Frond. The TX and Dana used SD cards.

Earlier builds were tested on the physical HP 360LX and in emulation on the Palm models with cards. The m125 and Dana used a 32 MiB FAT12 SD card and both CLIÉs used an original 16 MB Memory Stick.

## Make a collection

1. In **Device**, choose your handheld. On a Palm, choose a card or internal memory.
2. In **Capacity**, choose how much space to use. For Palm internal memory, leave room for the reader and other files.
3. In **Collection**, adjust the topics and choose **Introductions** or **Article sections**. Use **Add title list…** for your own titles or English Wikipedia URLs.
4. In **Build**, check the download size, choose a **Destination folder** and click **Build card** or **Build PDB**.

The builder remembers your choices. It picks an English Wikipedia snapshot from Kiwix and reuses downloads. To use your own ZIM, click **Choose source…** then **Use local ZIM…**. [Sources and cache folders](KIT.md#choose-a-source)

## Set up the device

For Windows, the builder puts the matching `pWiki.exe` in the output folder. If you downloaded a reader separately, extract `pWiki.exe` from the ZIP for your model.

### Handheld PC

1. Copy `Wikipedia.pwk` and `pWiki.exe` from the output folder to the top level of the CompactFlash card.
2. Put the card in the handheld and open **Storage Card** in **My Handheld PC**.
3. Start `pWiki.exe`, tap **Open** (or press **Ctrl+O**) and choose the `.pwk` file.

### Windows Mobile

1. Copy `Wikipedia.pwk` and `pWiki.exe` from the output folder to the same folder on the device or card.
2. Start `pWiki.exe` in **File Explorer**. It opens the collection beside it.

Tap **Menu** for **Packs**, **Open...** and **Exit**. On narrow screens, **Keys** toggles the on-screen keyboard and **&lt;** and **&gt;** turn pages. Wider screens show **Keyboard**, **Prev** and **Next**.

### Palm OS

In **Build**, click **Save Palm reader…**. Use HotSync to install `pWiki.prc` in internal memory. The same 68k reader runs on Palm OS 5 ARM devices such as the TX.

- **Palm card**. Copy `Wikipedia.pwk` to the top level of the SD card or Memory Stick. Tap **Open** after swapping cards.
- **Palm internal**. Install `Wikipedia.pdb` in internal memory using HotSync.

Open **pWiki** from **Applications**. It looks on the card first, then in internal memory. If **Applications** shows only the card, choose **All** or **Unfiled** to see the pWiki icon.

## Read articles

This describes the readers [built from source](#build-from-source). Version 0.8.0 and the desktop test builds have the same features in an older layout with more rows of controls, and don't have the shortcut list or close the Palm TX input area for you.

- Type the start of a title in the search box and tap a match. It's in the top row, labelled **Find** except on Windows Mobile.
- **Packs** lists the topics in the collection.
- Tap a link to follow it. Links to articles that aren't in your collection still show the title.
- **Prev** and **Next** page through matching titles or the open article. **Back** goes to the previous article and **Find** returns to the title list.

On the Palm TX, the input area closes when you open an article and comes back with the title list. On the AlphaSmart Dana, pWiki uses the full 560 × 160 screen.

### Keyboard

| Keys | Windows CE | AlphaSmart Dana |
| --- | --- | --- |
| Up / Down | Select a title or turn pages | Select a title or turn pages |
| Page Up / Page Down | Page through titles or an article | |
| Fn+Up / Fn+Down | | Move a page at a time |
| Tab / Shift+Tab | Select the next or previous link | Select the next or previous link |
| Enter | Open the selected title or link | Open the selected title or link |
| Esc | Go back | Go back from an article |
| Ctrl+O | Open a collection | Open the collection on the card |
| Ctrl+F | Title list | Title list |
| Ctrl+P | Packs | Packs |
| Ctrl+H | List the shortcuts on a Handheld PC, same as **?** | |

## Screenshots

| Choose the handheld | Choose the articles |
| --- | --- |
| <img src="doc/screenshots/card-builder-device.png" alt="Handheld choices in the desktop builder" width="400"> | <img src="doc/screenshots/card-builder-collection.png" alt="Topics and article detail for a local ZIM" width="400"> |

| HP 360LX title list |
| --- |
| <img src="doc/screenshots/title-index.png" alt="Title list on the HP 360LX" width="640"> |

| HP Jornada 720 with Hydrogen selected |
| --- |
| <img src="doc/screenshots/jornada-720-article.png" alt="Hydrogen selected in the Elements topic on the HP Jornada 720" width="640"> |

| Windows Mobile 6.5 portrait | On-screen keyboard | Landscape |
| --- | --- | --- |
| <img src="doc/screenshots/wm-carbon.png" alt="Carbon with the compact toolbar on Windows Mobile 6.5 Professional" width="240"> | <img src="doc/screenshots/wm-keys.png" alt="Title list above the on-screen keyboard" width="240"> | <img src="doc/screenshots/wm-land.png" alt="Carbon with Prev and Next in landscape" width="320"> |

| Palm IIIxe reading from internal memory |
| --- |
| <img src="doc/screenshots/palm-iiixe-oxygen.png" alt="Oxygen on the Palm IIIxe" width="160"> |

| Palm TX launcher | Palm TX title list | Palm TX article |
| --- | --- | --- |
| <img src="doc/screenshots/palm-tx-launcher.png" alt="pWiki icon in the Palm TX Applications launcher" width="200"> | <img src="doc/screenshots/palm-tx-title-list.png" alt="Title list on the Palm TX with the keyboard open" width="200"> | <img src="doc/screenshots/palm-tx-reading.png" alt="Hydrogen on the Palm TX with the input area closed" width="200"> |

| Palm m125 | Sony CLIÉ SL10 | Sony CLIÉ TG50 |
| --- | --- | --- |
| <img src="doc/screenshots/palm-m125-launcher.png" alt="Monochrome pWiki launcher icon on the Palm m125" width="160"> | <img src="doc/screenshots/palm-sl10-radium.png" alt="Radium on the Sony CLIÉ SL10" width="160"> | <img src="doc/screenshots/palm-tg50-chemical-elements.png" alt="The Elements topic on the Sony CLIÉ TG50" width="160"> |

| AlphaSmart Dana with a link selected |
| --- |
| <img src="doc/screenshots/palm-dana-keyboard.png" alt="The Hydrogen link selected on the full-width AlphaSmart Dana display" width="560"> |

## Build from source

Builds go to `/srv/debug/pWiki`. Set `BUILD_ROOT` in Make to use another folder.

### Windows CE and Windows Mobile readers

Use Wine with the WCE200 SH-3 tools from eMbedded Visual Tools 3.0 and the H/PC 2000 SDK. The Makefile looks for the compiler in `C:\evc3\cd1\WCE\WCE200\BIN` and the SDK headers in `C:\evc3\cd2\HPC30SDK\INCLUDE`. Python 3 with Pillow builds the icon resource.

```sh
make CE_PREFIX=/path/to/wine-prefix check-ce
```

For ARM, add the WCE300 tools in `C:\evc3\WCE\WCE300\BIN` and the Pocket PC SDK in `C:\evc3\POCKTSDK\PROGRAM FILES`. Build the Handheld PC and Windows Mobile readers separately.

```sh
make CE_PREFIX=/path/to/wine-prefix CE_TARGET=hpcarm check-ce
make CE_PREFIX=/path/to/wine-prefix CE_TARGET=mobile check-ce
```

The Wine prefix defaults to `build/wine-evc3` and the three builds go to `ce`, `hpcarm` and `mobile` under `BUILD_ROOT`. This checks an existing build against the Windows CE 2.0 SH-3 target and the HP 360LX COREDLL imports.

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

`make sample` builds `/srv/debug/pWiki/ce/sample.pwk`, which all four readers can open. Copy it to the card, search for `che` and open *Chemical elements*. Its last page ends at Fermium.

### Card builder kit

For standalone desktop builds, follow [Package the desktop apps](KIT.md#package-the-desktop-apps). The following command makes the Python kit.

Build all three Windows readers and the Palm PRC first, then run the packager.

```sh
python3 tools/package_kit.py
```

This makes `/srv/debug/pWiki/tools-kit/pWiki-card-builder.zip` with the builder, title lists and all four readers. Use `--build-root` to match a custom `BUILD_ROOT`, `--exe` to override the SH-3 reader or `--output` for a different destination.

### Build a card from the command line

For the same device choices as the desktop builder, use the [terminal picker](KIT.md#terminal-picker).

To build with a specific Windows reader, you need Python with `libzim` and a local English Wikipedia ZIM. A `nopic` or `maxi` ZIM keeps article sections and a `mini` ZIM has introductions.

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

To build a card file from JSON, run this command.

```sh
python3 tools/pack.py articles.json Wikipedia.pwk
```

[The archive format](FORMAT.md) describes the input fields and binary layout. The readers use the device's built-in fonts, so some characters show as `?`.
