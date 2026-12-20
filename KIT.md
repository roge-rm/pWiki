# pWiki card builder

The builder downloads an English Wikipedia ZIM from Kiwix and builds `Wikipedia.pwk` on your computer. Copy `Wikipedia.pwk` to the top level of your card.

- **Windows CE**. Copy `pWiki.exe` to the CompactFlash card. Start it from **Storage Card** and choose the collection with **Open**.
- **Palm OS**. Install `pWiki.prc` in internal memory. Put in the SD card or Memory Stick and open pWiki from **Applications**.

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
2. Choose 16, 32, 64, 128, 256 or 512 MB, or 1 GB, from **Preset**. This picks a starting collection and sets **Card capacity**. Change the topics or article detail to suit your card. To add your own list, use **Add title list…** with a UTF-8 file containing one title or English Wikipedia URL per line.
3. Choose an output folder and click **Build card**. The builder checks the card size after extracting your selections and reports any titles it couldn't find in the ZIM.
4. Copy `Wikipedia.pwk` to the card. For Windows CE, copy the bundled `pWiki.exe` as well. Install the Palm PRC separately.

Kiwix `mini` snapshots have introductions. Use `nopic` for sections. The English Best of Wikipedia with introductions is about 300 MB, and the complete English snapshot can take tens of GB. The builder keeps downloaded sources in `cache/zim` in the extracted folder and reuses them for later builds. Use **Refresh Kiwix sources** to check for a newer snapshot. [Kiwix catalogue](https://get.kiwix.org/en/solutions/catalog/)

The preset size is for the card files. **Choose source…** shows the separate ZIM download size. For a different card size, choose **Use destination** in **Card capacity** and select the mounted card.

## Terminal picker

Run `tools/zim_card.py` with the same Python environment. Use `--list-sources` for the Kiwix sources and `--list` for the topic IDs. Select a source with `--source` or supply a local file with `--zim`.

```sh
.venv/bin/python tools/zim_card.py --list-sources
.venv/bin/python tools/zim_card.py --preset 32mb --output pWiki-card
```

Use `--help` for the other options. On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

## Sources

Wikipedia contributors wrote the articles. The builder abridges the text and includes the source URL and Kiwix snapshot at the end of each article. The text is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The topic choices come from [Wikipedia's Level 3 Vital Articles](https://en.wikipedia.org/w/index.php?oldid=1392358036) and [Level 4 Vital Articles](https://en.wikipedia.org/wiki/Wikipedia:Vital_articles/Level_4).
