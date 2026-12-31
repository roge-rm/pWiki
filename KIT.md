# pWiki card builder

Choose articles from an English Wikipedia snapshot from Kiwix and put them on a card or in your Palm's internal memory. The builder includes the readers for all five device choices.

| Device | Terminal option | Reader in the Python kit |
| --- | --- | --- |
| HP 360LX | `--device hpc-sh3` (default) | `pWiki.exe` |
| Jornada 720/728/820 | `--device hpc-arm` | `hpcarm/pWiki.exe` |
| Windows Mobile | `--device winmobile-arm` | `mobile/pWiki.exe` |
| Palm card | `--device palm-card` | `palm/pWiki.prc` |
| Palm internal | `--device palm-internal` | `palm/pWiki.prc` |

## Open the desktop builder

The standalone apps are test builds on the `desktop-builder` branch. They include Python, Tk and `libzim`. The [0.8.0 release](https://github.com/roge-rm/pWiki/releases/tag/v0.8.0) has the earlier Python kit and [separate instructions](https://github.com/roge-rm/pWiki/blob/v0.8.0/KIT.md).

Sign in to GitHub, open a successful [desktop build](https://github.com/roge-rm/pWiki/actions?query=branch%3Adesktop-builder), download the artifact for your computer and extract the ZIP.

| Computer | What to open |
| --- | --- |
| Windows x64 | Run `pWiki-card-builder-windows-x86_64.exe`. |
| Linux x86-64 | In the file permissions, allow `pWiki-card-builder-linux-x86_64.AppImage` to run as a program, then open it. |
| Mac with Apple silicon | Open `pWiki-card-builder-macos-arm64.dmg` and drag **pWiki Card Builder** to **Applications**. |
| Mac with Intel | Open `pWiki-card-builder-macos-x86_64.dmg` and drag **pWiki Card Builder** to **Applications**. |

Windows and macOS may warn you or block these test builds. The Windows executable is unsigned. The Mac apps have ad hoc signatures and haven’t been notarised by Apple.

On Linux without FUSE, run this command from the extracted folder.

```sh
./pWiki-card-builder-linux-x86_64.AppImage --appimage-extract-and-run
```

## Build a collection

1. In **Device**, choose your handheld and click **Choose capacity**.
2. In **Capacity**, pick the space available for the files. For Palm internal memory, choose 2, 4 or 6 MB. For a mounted card, **Use destination** checks the free space in the folder you choose in step 4.
3. In **Collection**, keep the starting topics or change the **Preset**, individual topics and **Article text**. Use **Add title list…** with a UTF-8 file containing one title or English Wikipedia URL per line. Click **Review collection**.
4. In **Build**, check the source download size and **Destination folder**. Use **Browse…** to choose a folder or card. To create a folder inside it, click **New folder…** and enter a name. The builder selects the new folder automatically.

Click **Build card** or **Build PDB** for internal Palm memory. The builder checks the size after extracting your selections and reports any titles it couldn't find.

The builder remembers your choices. You can cancel during download or extraction. The previous collection stays in place and completed downloads are saved.

## Choose a source

**Automatic** prefers a suitable English Wikipedia snapshot already on disk. It looks for Best of Wikipedia or All of Wikipedia. For introductions it can use a `mini` snapshot, about 300 MB for Best of Wikipedia. For article sections it picks `nopic`. The complete English snapshot can take tens of GB.

Click **Choose source…** to pick a snapshot by date and size, **Refresh Kiwix sources** to check for a newer edition or **Use local ZIM…** to open a file you already have. [Kiwix catalogue](https://get.kiwix.org/en/solutions/catalog/)

You can reuse verified downloads offline. The desktop builder keeps them in your account.

| System | Default ZIM folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\pWiki\Cache\zim` |
| Linux | `~/.cache/pWiki/zim` or `$XDG_CACHE_HOME/pWiki/zim` |
| macOS | `~/Library/Caches/pWiki/zim` |

## Copy the files

- **HP 360LX** or **Jornada 720/728/820**. Copy `Wikipedia.pwk` and `pWiki.exe` from the output folder to the top level of the CompactFlash card. Start the reader from **Storage Card** and tap **Open** to choose the collection.
- **Windows Mobile**. Copy both output files to the same folder on the device or card. Start `pWiki.exe` to open `Wikipedia.pwk` automatically.
- **Palm card**. Click **Save Palm reader…** in **Build** and install `pWiki.prc` in internal memory using HotSync. Copy `Wikipedia.pwk` to the top level of the SD card or Memory Stick.
- **Palm internal**. Click **Save Palm reader…** in **Build** and install `pWiki.prc` and the new `Wikipedia.pdb` in internal memory using HotSync. Leave room for the reader and your other files.

On Palm OS, open **pWiki** from **Applications**. The reader looks on the card first, then in internal memory.

## Run the Python kit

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

## Terminal picker

Run `tools/zim_card.py` from the extracted Python kit. It caches downloads in `cache/zim` in the kit. Use `--cache` to share the desktop ZIM folder. Use `--list-sources` for the Kiwix sources and `--list` for the topic IDs. Select a source with `--source` or supply a local file with `--zim`.

```sh
.venv/bin/python tools/zim_card.py --list-sources
.venv/bin/python tools/zim_card.py --device hpc-arm --preset 32mb --output pWiki-card
.venv/bin/python tools/zim_card.py --device palm-internal --preset 4mb --output pWiki-palm
```

Use `--help` for the other options. On Windows, use `.venv\Scripts\python.exe` in place of `.venv/bin/python`.

## Package the desktop apps

The [Desktop card builder workflow](https://github.com/roge-rm/pWiki/blob/desktop-builder/.github/workflows/desktop.yml) runs on pushes to `desktop-builder`. Once the workflow is on the default branch, you can also choose **Actions**, **Desktop card builder**, **Run workflow** and select a branch.

Each runner uses Python 3.13 and the pinned packages in `tools/requirements-desktop.txt`. The packager checks the SHA256 of the 0.8.0 kit, takes only its four readers and uses the code and title lists from the checkout. It runs on the target system. The workflow runs each packaged app with `--self-test` before uploading it.

To build locally, download [the 0.8.0 kit](https://github.com/roge-rm/pWiki/releases/download/v0.8.0/pWiki-card-builder.zip) to `build/kit.zip`. In a Python environment with Tk, run these commands from the checkout on Windows or macOS.

```sh
python -m pip install -r tools/requirements-desktop.txt
python tools/package_desktop.py --kit build/kit.zip
```

On Linux, use the workflow's pinned `appimagetool` and type 2 runtime and pass `--appimagetool build/appimagetool --runtime-file build/runtime-x86_64` as well. Output goes to `build/desktop`. For another kit, supply its path and trusted digest with `--kit` and `--kit-sha256`.

## Sources

Wikipedia contributors wrote the articles. The builder abridges the text and includes the source URL and Kiwix snapshot at the end of each article. The text is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

The topic choices come from [Wikipedia's Level 3 Vital Articles](https://en.wikipedia.org/w/index.php?oldid=1392358036) and [Level 4 Vital Articles](https://en.wikipedia.org/wiki/Wikipedia:Vital_articles/Level_4).
