#!/usr/bin/env python3
"""Build the desktop card builder on its target operating system."""

import argparse
import hashlib
from importlib.metadata import distribution
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
NAME = "pWiki Card Builder"
KIT_HASH = "4c5865921f24f07b5c4cb0b4420d5ca89e8bda3b2c0c2aba3ea5a94eda028518"
READERS = ("pWiki.exe", "hpcarm/pWiki.exe", "mobile/pWiki.exe", "palm/pWiki.prc")
DATA = ("packs/topics.json", "packs/vital-1000.txt", "ce/icons/pWiki-32.png")
RUNTIME_HASH = "2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"


def verify(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"SHA256 mismatch for {path}")


def freeze(work, kit, digest):
    # Only the four readers come from the kit. Use this checkout's code and lists.
    verify(kit, digest)
    with ZipFile(kit) as source:
        for name in READERS:
            path = work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source.read("pWiki-card-builder/" + name))

    dist = work / "dist"
    command = [
        sys.executable, "-m", "PyInstaller", "--name", NAME, "--windowed", "--disable-windowed-traceback",
        "--onefile" if sys.platform == "win32" else "--onedir", "--noupx",
        "--specpath", str(work), "--workpath", str(work / "work"), "--distpath", str(dist),
        "--hidden-import", "libzim", "--hidden-import", "importlib.abc",
        "--hidden-import", "uuid", "--hidden-import", "certifi",
        "--copy-metadata", "libzim",
    ]
    # libzim.reader and libzim.writer are created inside one compiled extension.
    zim = distribution("libzim")
    for item in zim.files:
        if item.name.endswith((".dll", ".dylib", ".so.9")):
            command.extend(["--add-binary", f"{zim.locate_file(item)}:{item.parent}"])
    for name in (*READERS, *DATA):
        path = (work if name in READERS else ROOT) / name
        command.extend(["--add-data", f"{path}:{Path(name).parent}"])
    if sys.platform == "darwin":
        command.extend(["--osx-bundle-identifier", "com.roge-rm.pwiki.builder"])
    if sys.platform in ("win32", "darwin"):
        with Image.open(ROOT / DATA[-1]) as logo:
            icon = work / ("builder.ico" if sys.platform == "win32" else "builder.icns")
            logo.convert("RGBA").resize((1024, 1024), Image.Resampling.NEAREST).save(icon)
        command.extend(["--icon", str(icon)])
    subprocess.run([*command, str(ROOT / "tools/card_picker.py")], check=True)
    return dist


def appimage(dist, output, tool, runtime):
    verify(runtime, RUNTIME_HASH)
    app = dist / NAME
    (app / "AppRun").symlink_to(NAME)
    (app / "pwiki-builder.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={NAME}\nExec=AppRun\n"
        "Icon=pwiki-builder\nCategories=Education;\nTerminal=false\n",
        encoding="utf-8")
    shutil.copyfile(ROOT / DATA[-1], app / "pwiki-builder.png")
    subprocess.run([str(tool), "--runtime-file", str(runtime), str(app), str(output)],
                   env=dict(os.environ, ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1"),
                   check=True)


def dmg(dist, output):
    folder = dist / "install"
    folder.mkdir()
    app = dist / (NAME + ".app")
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
    app.rename(folder / app.name)
    (folder / "Applications").symlink_to("/Applications")
    subprocess.run(["hdiutil", "create", "-volname", NAME, "-srcfolder", str(folder),
                    "-format", "UDZO", str(output)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kit", type=Path, required=True, help="pWiki-card-builder.zip")
    parser.add_argument("--kit-sha256", default=KIT_HASH, help="defaults to the 0.8.0 kit digest")
    parser.add_argument("--output", type=Path, default=ROOT / "build/desktop")
    parser.add_argument("--appimagetool", default="appimagetool")
    parser.add_argument("--runtime-file", type=Path, help="AppImage 20251108 runtime-x86_64")
    args = parser.parse_args()
    arch = platform.machine().lower().replace("amd64", "x86_64")
    targets = {
        ("win32", "x86_64"): "windows-x86_64.exe",
        ("linux", "x86_64"): "linux-x86_64.AppImage",
        ("darwin", "x86_64"): "macos-x86_64.dmg",
        ("darwin", "arm64"): "macos-arm64.dmg",
    }
    suffix = targets.get((sys.platform, arch))
    if not suffix:
        parser.error(f"Unsupported host {sys.platform} {arch}")
    if sys.platform == "linux":
        tool = shutil.which(args.appimagetool)
        if not tool or not args.runtime_file:
            parser.error("Linux needs appimagetool and --runtime-file")
    args.output.mkdir(exist_ok=True, parents=True)
    output = args.output.resolve() / ("pWiki-card-builder-" + suffix)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        dist = freeze(work, args.kit, args.kit_sha256)
        staged = work / output.name
        if sys.platform == "darwin":
            dmg(dist, staged)
        elif sys.platform == "linux":
            appimage(dist, staged, tool, args.runtime_file)
        else:
            (dist / (NAME + ".exe")).rename(staged)
        staged.replace(output)
    print(output)


if __name__ == "__main__":
    main()
