#!/usr/bin/env python3
"""Check a pWiki executable against the HP 360LX target."""

import argparse
import struct
from pathlib import Path


# Keep the verified ROM ordinals separate from the linker's import definitions.
ROM_ORDINALS = Path(__file__).resolve().parents[1] / "ce/hp360lx-coredll-ordinals.txt"


def check(data, rom_ordinals):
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
    if (machine, magic, version, subsystem) != (0x1A2, 0x10B, (2, 0), 9):
        raise ValueError("expected SH-3 PE32 with Windows CE 2.0 GUI subsystem")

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
    for relative in range(0, import_size - 19, 20):
        descriptor = offset_of(import_rva + relative, 20)
        lookup, stamp, chain, name, iat = read("IIIII", descriptor)
        if not any((lookup, stamp, chain, name, iat)):
            if checked:
                return checked
            raise ValueError("missing COREDLL imports")
        dll = b"coredll.dll\0"
        name_offset = offset_of(name, len(dll))
        if data[name_offset:name_offset + len(dll)].lower() != dll:
            raise ValueError("unexpected import library, expected COREDLL.DLL")
        slot = lookup or iat
        while True:
            entry, = read("I", offset_of(slot, 4))
            if not entry:
                break
            ordinal = entry & 0xFFFF
            if entry != (0x80000000 | ordinal) or ordinal not in rom_ordinals:
                raise ValueError(f"invalid COREDLL import {entry:#x}")
            checked += 1
            slot += 4
    raise ValueError("unterminated import directory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    image = parser.parse_args().image
    try:
        ordinals = {int(value) for value in ROM_ORDINALS.read_text().split()}
        count = check(image.read_bytes(), ordinals)
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f"{image}: {error}\n")
    print(f"{image}: Windows CE 2.0 SH-3, {count} ROM ordinal imports checked")


if __name__ == "__main__":
    main()
