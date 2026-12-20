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

Get the readers from the [PDA downloads page](https://hunke.ws/pda/). The desktop card builder and both readers are on [GitHub Releases](https://github.com/roge-rm/pWiki/releases/latest).

## Prepare a card

Use CompactFlash, SD or Memory Stick as listed above. [Build a Wikipedia collection](#make-your-own-collection) and copy `Wikipedia.pwk` to the top level of the card.

### Windows CE

Copy `pWiki.exe` to the card as well. It's in the Windows CE reader ZIP and the desktop card builder ZIP. Eject the card and put it in the HP 360LX. Open **Storage Card** in **My Handheld PC** and start `pWiki.exe`. Tap **Open** or press **Ctrl+O** and choose the `.pwk` file.

### Palm OS

Install `pWiki.prc` in the Palm's internal memory. Eject the card from your computer, put it in the Palm and open **pWiki** from **Applications**. pWiki looks for `Wikipedia.pwk` on the card. Tap **Open** after swapping cards. If Applications shows only the card, choose **All** or **Unfiled** to see the pWiki icon.

## Read articles

Type the start of a title in **Find title** on Windows CE or **Find** on Palm OS. Tap a match to read it. Use **Packs** to browse the topics in a collection.

Tap a link to follow it. A link to an article outside your collection still shows the title. Use **Prev** and **Next** to page through the article, **Back** to return to the previous article and **Find** to return to the title list.

On Windows CE, use **Up** and **Down** to select a title or turn pages. Press **Enter** to open the selection. In an article, use **Tab** or **Shift+Tab** to select a link. **Esc** goes back, **Ctrl+F** opens the title list and **Ctrl+P** opens Packs.

On the Palm TX, close the input area to see more of the page. On the AlphaSmart Dana, pWiki uses the full 560 × 160 screen.

### Dana keyboard

| Keys | What they do |
| --- | --- |
| Up / Down | Move through title results or turn pages in an article |
| Fn+Up / Fn+Down | Move a page at a time |
| Tab / Shift+Tab | Select the next or previous link in an article |
| Enter | Open the selected title or link |
| Esc | Go back from an article |
| Ctrl+O / Ctrl+P / Ctrl+F | Open the collection on the card / show Packs / return to Find |

![Title list on the HP 360LX](doc/screenshots/title-index.png)

<img src="doc/screenshots/palm-tx-launcher.png" alt="pWiki icon in the Palm TX Applications launcher" width="200"> <img src="doc/screenshots/palm-tx-title-list.png" alt="Title list on the Palm TX with the keyboard open" width="200"> <img src="doc/screenshots/palm-tx-reading.png" alt="Actinium on the Palm TX with the input area closed" width="200">

<img src="doc/screenshots/palm-m125-launcher.png" alt="Monochrome pWiki launcher icon on the Palm m125" width="160"> <img src="doc/screenshots/palm-sl10-radium.png" alt="Radium on the Sony CLIÉ SL10" width="160"> <img src="doc/screenshots/palm-tg50-chemical-elements.png" alt="Chemical elements on the Sony CLIÉ TG50" width="160">

<img src="doc/screenshots/palm-dana-keyboard.png" alt="The Radium link selected on the full-width AlphaSmart Dana display" width="560">

## Make your own collection

Extract `pWiki-card-builder.zip` on your computer. The builder needs Python with Tk and `libzim`. See the [kit instructions](KIT.md) for setup and terminal commands.

1. Open **Choose source…** to pick an English Wikipedia snapshot from Kiwix. The picker shows each snapshot's date and download size. Use **Use local ZIM…** if you have a copy already.
2. Use the **Preset** dropdown to choose a starting collection for a 16 MB to 1 GB card. You can change the topics and choose **Introductions** or **Article sections** for each one. Use **Add title list…** to include your own list of titles or English Wikipedia URLs.
3. Choose an output folder and click **Build card**. The builder downloads the selected ZIM if needed and keeps it in `cache/zim` inside the extracted builder folder. It checks the card size after extracting the articles and reports titles it couldn't find.
4. Copy `Wikipedia.pwk` to the top level of the card. Copy `pWiki.exe` as well for Windows CE. Install the Palm PRC separately.

The ZIM stays on your computer. The English Best of Wikipedia with introductions is about 300 MB. The full English Wikipedia without pictures can take tens of GB. The picker shows the estimated download size before you build.

A Kiwix `mini` source has introductions. Choose `nopic` for article sections. Use **Refresh Kiwix sources** to check for newer snapshots. [Kiwix catalogue](https://get.kiwix.org/en/solutions/catalog/)

![The card builder showing the card-size preset dropdown and Kiwix download size](doc/screenshots/card-builder-presets.png)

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

Build the Windows CE reader, then package the desktop tools.

```sh
python3 tools/package_kit.py
```

This creates `pWiki-card-builder.zip` in `/srv/debug/pWiki/tools-kit`. The ZIP contains the builder, title lists and the Windows CE reader. Use `--exe` for a different reader build or `--output` for a different download folder.

## Build a Wikipedia card from a local ZIM

Use Python with `libzim` and a local English Wikipedia ZIM. Pick a Kiwix `nopic` or `maxi` ZIM to keep article sections. A `mini` ZIM has introductions.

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
