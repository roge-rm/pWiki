#!/usr/bin/env python3
"""Check a pWiki executable for Windows CE or Windows Mobile."""

import argparse
import struct
from pathlib import Path


# Keep the verified ROM ordinals separate from the linker's import definitions.
ROM_ORDINALS = Path(__file__).resolve().parents[1] / "ce/hp360lx-coredll-ordinals.txt"
TARGETS = {
    "sh3": (0x1A2, (2, 0), "Windows CE 2.0 SH-3"),
    "hpcarm": (0x1C0, (2, 11), "Windows CE 2.11 ARM"),
    "mobile": (0x1C0, (4, 20), "Windows Mobile ARM"),
}


def check(data, rom_ordinals, target="sh3"):
    def read(fmt, offset):
        return struct.unpack_from("<" + fmt, data, offset)

    if not data.startswith(b"MZ"):
        raise ValueError("missing DOS header")
    pe, = read("I", 0x3C)
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("missing PE header")

    machine, section_count = read("HH", pe + 4)
    optional_size, = read("H", pe + 20)
    optional = pe + 24
    magic, = read("H", optional)
    version = read("HH", optional + 48)
    subsystem, = read("H", optional + 68)
    cpu, minimum, label = TARGETS[target]
    if (machine, magic, version, subsystem) != (cpu, 0x10B, minimum, 9):
        raise ValueError(f"expected a {label} PE32 GUI executable")

    if optional_size < 112 or read("I", optional + 92)[0] < 2:
        raise ValueError("missing import directory")
    import_rva, import_size = read("II", optional + 104)
    if not import_rva or import_size < 40:
        raise ValueError("missing import directory")

    section_table = optional + optional_size
    sections = [read("III", section_table + 40 * index + 12)
                for index in range(section_count)]

    def offset_of(rva, size):
        for address, raw_size, offset in sections:
            relative = rva - address
            if 0 <= relative and relative + size <= raw_size:
                start = offset + relative
                if start + size <= len(data):
                    return start
        raise ValueError(f"unmapped address {rva:#x}")

    checked = 0
    required = {b"coredll.dll"}
    if target == "mobile":
        required.add(b"aygshell.dll")
    for relative in range(0, import_size - 19, 20):
        descriptor = offset_of(import_rva + relative, 20)
        lookup, stamp, chain, name, iat = read("IIIII", descriptor)
        if not any((lookup, stamp, chain, name, iat)):
            if not required:
                return checked
            raise ValueError("missing required imports")
        for dll in required:
            start = offset_of(name, len(dll) + 1)
            if data[start:start + len(dll) + 1].lower() == dll + b"\0":
                break
        else:
            raise ValueError("unexpected import library")
        required.remove(dll)
        slot = lookup or iat
        if not read("I", offset_of(slot, 4))[0]:
            raise ValueError(f"empty import list for {dll!r}")
        while True:
            entry, = read("I", offset_of(slot, 4))
            if not entry:
                break
            ordinal = entry & 0xFFFF
            if (entry != (0x80000000 | ordinal) or not ordinal or
                    (target == "sh3" and ordinal not in rom_ordinals)):
                raise ValueError(f"invalid {dll.decode()} import {entry:#x}")
            checked += 1
            slot += 4
    raise ValueError("unterminated import directory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--target", choices=TARGETS, default="sh3")
    args = parser.parse_args()
    image = args.image
    try:
        ordinals = set()
        if args.target == "sh3":
            ordinals = {int(value) for value in ROM_ORDINALS.read_text().split()}
        count = check(image.read_bytes(), ordinals, args.target)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"{image}: {error}\n")
    print(f"{image}: {TARGETS[args.target][2]}, {count} ordinal imports checked")


if __name__ == "__main__":
    main()
