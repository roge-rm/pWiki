# pWiki card builder

Use the ready-to-copy 128 MB or 1 GB ZIP if you want a complete card. Extract `pWiki.exe` and `Wikipedia.pwk` to your CompactFlash card. On the HP 360LX, start pWiki, choose **Open** and select `Wikipedia.pwk`.

On Palm OS, install `pWiki.prc` in internal memory and copy `Wikipedia.pwk` to the top level of the SD card or Memory Stick.

## Choose your own packs

1. Extract the desktop builder ZIP on your computer. It needs Python 3.9 or newer. For the windowed picker, install Python with Tk.
2. Download the individual `.pwpack` files you want. Put them beside `catalogue.json` in the builder folder, or keep them in a separate folder with the downloaded catalogue.
3. On Windows, open `Open card builder.cmd`. On Linux or macOS, run `python3 tools/card_picker.py` from the extracted folder.
4. If you keep the packs in a separate folder, open that folder’s catalogue. Choose the packs and pick **Introductions** or **Sections**. The size includes the reader and counts an article once if it is in several packs.
5. Choose your card or a folder and build. If you choose a folder, copy `Wikipedia.pwk` to the card. On the HP 360LX, copy `pWiki.exe` as well.

If the catalogue is hosted online with its packs, you can open that catalogue URL. The builder downloads the selected packs and caches them for later. Keep the builder folder on your computer.

For the terminal picker, run `python3 tools/card_builder.py`. Run the same command with `--help` for scripting options.

To add titles outside the catalogue, use a local English Wikipedia ZIM and a UTF-8 text file with one title or Wikipedia URL per line. This option needs Python's `libzim` package. A Kiwix `nopic` ZIM includes article sections.

## Sources

The ready-to-copy cards and downloadable topic packs use the June 2026 English Wikipedia Kiwix snapshot. Wikipedia contributors wrote the articles. The text is abridged and licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Each article ends with its source URL and snapshot.

The topic choices come from [Wikipedia's Level 3 Vital Articles](https://en.wikipedia.org/w/index.php?oldid=1392358036) and [Level 4 Vital Articles](https://en.wikipedia.org/wiki/Wikipedia:Vital_articles/Level_4).
