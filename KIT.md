# pWiki card builder

Use a starter ZIP for the small chemical elements sample, or a ready-to-copy 128 MB or 1 GB ZIP for a Wikipedia collection. Copy `sample.pwk` or `Wikipedia.pwk` to the top level of your card.

- **Windows CE**. Copy `pWiki.exe` to the CompactFlash card. Start it from **Storage Card** and choose the collection with **Open**.
- **Palm OS**. Install `pWiki.prc` in internal memory. Put in the SD card or Memory Stick and open pWiki from **Applications**. **Palm reader + sample** includes the PRC and sample. **Palm reader only** is the same PRC by itself.

## Choose your own packs

1. Extract the desktop builder ZIP on your computer. It needs Python 3.9 or newer. For the windowed picker, install Python with Tk.
2. On Windows, open `Open card builder.cmd`. On Linux or macOS, run `python3 tools/card_picker.py` from the extracted folder.
3. Choose the packs and pick **Introductions** or **Article sections**. The size includes the reader and counts an article once if it is in several packs.
4. Choose an output folder and click **Build card**. Copy `Wikipedia.pwk` to the top level of the card. For Windows CE, copy `pWiki.exe` as well. Install the Palm PRC separately.

If the catalogue includes a download address, the builder gets the packs you select. It keeps them in `cache/packs` in the extracted builder folder and reuses them on later builds. You can also put downloaded `.pwpack` files beside `catalogue.json` for an offline build. For a different catalogue, use **Choose catalogue…** to open its file or URL.

For the terminal picker, run `python3 tools/card_builder.py`. Run the same command with `--help` for scripting options.

To add titles outside the catalogue, use a local English Wikipedia ZIM and a UTF-8 text file with one title or Wikipedia URL per line. This option needs Python's `libzim` package. A Kiwix `nopic` ZIM includes article sections.

## Sources

The ready-to-copy cards and downloadable topic packs use the June 2026 English Wikipedia Kiwix snapshot. Wikipedia contributors wrote the articles. The text is abridged and licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each article ends with its source URL and snapshot.

The topic choices come from [Wikipedia's Level 3 Vital Articles](https://en.wikipedia.org/w/index.php?oldid=1392358036) and [Level 4 Vital Articles](https://en.wikipedia.org/wiki/Wikipedia:Vital_articles/Level_4).
