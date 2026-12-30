# pWiki card builder

Choose articles from an English Wikipedia snapshot from Kiwix and put them on a card or in your Palm's internal memory. The ZIP includes the readers for all five choices under **Device**.

| Device | Terminal option | Reader in the ZIP |
| --- | --- | --- |
| HP 360LX | `--device hpc-sh3` (default) | `pWiki.exe` |
| Jornada 720/728/820 | `--device hpc-arm` | `hpcarm/pWiki.exe` |
| Windows Mobile | `--device winmobile-arm` | `mobile/pWiki.exe` |
| Palm card | `--device palm-card` | `palm/pWiki.prc` |
| Palm internal | `--device palm-internal` | `palm/pWiki.prc` |

## Set up the builder

Extract the desktop builder ZIP. Use CPython 3.11 or newer from a version supported by `libzim`. The windowed picker also needs Tk. Run these commands from the extracted folder. [libzim installation and supported platforms](https://pypi.org/project/libzim/#installation)

On Windows, create the environment and install `libzim`. Open `Open card builder.cmd` to start the builder.

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install libzim
```

On Linux or macOS, run these commands.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install libzim
.venv/bin/python tools/card_picker.py
```

## Build a collection

1. Open **Choose source…** and pick an English Wikipedia snapshot by date and download size. Use **Use local ZIM…** if you have one already.
2. Choose your **Device** and **Preset**. The preset selects topics and sets **Capacity**. For **Palm internal**, start with 2, 4 or 6 MB depending on the free memory on your Palm. The default is 4 MB.
3. Change the topics or article detail to suit your device. To add your own list, use **Add title list…** with a UTF-8 file containing one title or English Wikipedia URL per line.
4. Choose an output folder and click **Build card** or **Build PDB** for internal Palm memory. The builder checks the size after extracting your selections and reports any titles it couldn't find in the ZIM.

Kiwix `mini` snapshots have introductions. Use `nopic` for sections. The English Best of Wikipedia with introductions is about 300 MB, and the complete English snapshot can take tens of GB. The builder keeps downloaded sources in `cache/zim` in the extracted folder and reuses them for later builds. Use **Refresh Kiwix sources** to check for a newer snapshot. [Kiwix catalogue](https://get.kiwix.org/en/solutions/catalog/)

You can cancel during download or extraction. The builder finishes the current step before stopping and keeps the previous card files. A completed download stays in the cache.

The preset size is for the output files. **Choose source…** shows the separate ZIM download size. For a different card size, choose **Use destination** in **Capacity** and select the mounted card.

## Copy the files

- **HP 360LX** or **Jornada 720/728/820**. Copy `Wikipedia.pwk` and `pWiki.exe` from the output folder to the top level of the CompactFlash card. Start the reader from **Storage Card** and tap **Open** to choose the collection.
- **Windows Mobile**. Copy both output files to the same folder on the device or card. Start `pWiki.exe` to open `Wikipedia.pwk` automatically.
- **Palm card**. Install `palm/pWiki.prc` from the kit in internal memory using HotSync. Copy `Wikipedia.pwk` to the top level of the SD card or Memory Stick.
- **Palm internal**. Install `palm/pWiki.prc` and the new `Wikipedia.pdb` in internal memory using HotSync. Leave room for the reader and your other files.

On Palm OS, open **pWiki** from **Applications**. The reader looks on the card first, then in internal memory.

## Terminal picker

Run `tools/zim_card.py` with the same Python environment. Use `--list-sources` for the Kiwix sources and `--list` for the topic IDs. Select a source with `--source` or supply a local file with `--zim`.

```sh
.venv/bin/python tools/zim_card.py --list-sources
.venv/bin/python tools/zim_card.py --device hpc-arm --preset 32mb --output pWiki-card
.venv/bin/python tools/zim_card.py --device palm-internal --preset 4mb --output pWiki-palm
```

Use `--help` for the other options. On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

## Sources

Wikipedia contributors wrote the articles. The builder abridges the text and includes the source URL and Kiwix snapshot at the end of each article. The text is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The topic choices come from [Wikipedia's Level 3 Vital Articles](https://en.wikipedia.org/w/index.php?oldid=1392358036) and [Level 4 Vital Articles](https://en.wikipedia.org/wiki/Wikipedia:Vital_articles/Level_4).
