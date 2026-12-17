#!/usr/bin/env python3
"""Fail when any given `.riv` file embeds a font instead of referencing it.

Prints each embedded font's file path and font family, and exits 1 if there are any.
"""

import re
import struct
import sys

LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/"

# sfnt version tags that open every TrueType and OpenType font file
SFNT_SIGNATURE = re.compile(rb"\x00\x01\x00\x00|OTTO|true")

# Tables that read_font_info requires before treating bytes as a font
REQUIRED_TABLES = {b"cmap", b"head", b"maxp", b"name"}

# Rive record types and properties, from
# https://github.com/rive-app/rive-runtime/tree/main/dev/defs
RIVE_ARTBOARD = 1
RIVE_FILE_ASSET_CONTENTS = 106
RIVE_FONT_ASSET = 141
RIVE_ASSET_ID = 204
RIVE_BYTES = 212


def read_font_info(data, offset):
    """Return the (family, version, weight class, italic) of the font at offset, or None."""
    try:
        # Read the table directory, rejecting anything that isn't a whole font
        num_tables = int.from_bytes(data[offset + 4 : offset + 6], "big")
        directory = data[offset + 12 : offset + 12 + 16 * num_tables]
        if not 4 <= num_tables <= 64 or len(directory) < 16 * num_tables:
            return None
        tables = {r[0]: (offset + r[2], r[3]) for r in struct.iter_unpack(">4sIII", directory)}
        if not tables.keys() >= REQUIRED_TABLES or any(
            o + n > len(data) for o, n in tables.values()
        ):
            return None

        # Read the name records, preferring the typographic family (16) over the legacy one (1)
        name_offset = tables[b"name"][0]
        _, count, strings = struct.unpack(">HHH", data[name_offset : name_offset + 6])
        names = {}
        for record in struct.iter_unpack(
            ">HHHHHH", data[name_offset + 6 : name_offset + 6 + 12 * count]
        ):
            start = name_offset + strings + record[5]
            # Unicode and Windows platform names are UTF-16, and Mac ones are single-byte
            names.setdefault(
                record[3],
                data[start : start + record[4]].decode(
                    "utf-16-be" if record[0] in (0, 3) else "latin-1", "replace"
                ),
            )
    except struct.error:
        return None

    # Read the weight class and the italic bit of fsSelection from the optional OS/2 table
    os2 = tables.get(b"OS/2", (len(data), 0))[0]
    weight = int.from_bytes(data[os2 + 4 : os2 + 6], "big")
    italic = bool(data[os2 + 63 : os2 + 64] and data[os2 + 63] & 1)
    return names.get(16, names.get(1, "")), names.get(5, ""), weight, italic


def read_varuint(data, i):
    """Return the LEB128 number at i and the index after it."""
    value = shift = 0
    while True:
        value |= (data[i] & 0x7F) << shift
        i += 1
        if data[i - 1] < 0x80:
            return value, i
        shift += 7


def read_rive_fonts(data):
    """Return {asset ID: embedded font bytes, or None if referenced} for a `.riv`'s font assets.

    Returns None if the file can't be read.
    """
    try:
        # Skip the fingerprint, major and minor versions, and file ID
        # (https://rive.app/docs/runtimes/advanced-topic/format)
        i = 4
        for _ in range(3):
            _, i = read_varuint(data, i)

        # Read the table of contents, which packs four 2-bit field types into each 32-bit word
        keys = []
        key, i = read_varuint(data, i)
        while key:
            keys.append(key)
            key, i = read_varuint(data, i)
        field_types = {}
        word = 0
        for n, key in enumerate(keys):
            if n % 4 == 0:
                word = int.from_bytes(data[i : i + 4], "little")
                i += 4
            field_types[key] = word >> (2 * (n % 4)) & 3

        # Read the records before the first artboard. A font's contents record follows its font
        # asset record only when the font is embedded. Stop at a property that the table of
        # contents leaves out
        fonts = {}
        record = asset_id = None
        start = i
        while i < len(data):
            start, previous, contents = i, record, None
            record, i = read_varuint(data, i)
            if record == RIVE_ARTBOARD:
                break
            key, i = read_varuint(data, i)
            while key in field_types:
                # Field types are varuint (0), length-prefixed bytes (1), float (2), and color (3)
                if field_types[key] == 0:
                    value, i = read_varuint(data, i)
                elif field_types[key] == 1:
                    length, i = read_varuint(data, i)
                    value, i = data[i : i + length], i + length
                else:
                    value, i = data[i : i + 4], i + 4
                if (record, key) == (RIVE_FONT_ASSET, RIVE_ASSET_ID):
                    asset_id = value
                elif (record, key) == (RIVE_FILE_ASSET_CONTENTS, RIVE_BYTES):
                    contents = value
                key, i = read_varuint(data, i)
            if key:
                break
            if record == RIVE_FONT_ASSET:
                fonts[asset_id] = None
            elif record == RIVE_FILE_ASSET_CONTENTS and previous == RIVE_FONT_ASSET and contents:
                fonts[asset_id] = contents

        # Return None if a font appears past where reading stopped
        if any(read_font_info(data, m.start()) for m in SFNT_SIGNATURE.finditer(data, start)):
            return None
        return fonts
    except IndexError:
        return None


def find_embedded_families(data):
    """Return the family name of each font embedded in a `.riv` file's bytes."""
    fonts = read_rive_fonts(data)
    if fonts is None:
        # Scan the whole file for sfnt data when its records can't be read
        infos = (read_font_info(data, m.start()) for m in SFNT_SIGNATURE.finditer(data))
    else:
        infos = (read_font_info(font, 0) for font in fonts.values() if font is not None)
        infos = (info or ("",) for info in infos)
    return [info[0] for info in infos if info]


def main(paths):
    """Print each embedded font in the given `.riv` files and return 1 if there are any."""
    status = 0
    for path in paths:
        with open(path, "rb") as file:
            data = file.read()

        # Skip LFS pointers, which checkouts without LFS content have instead of the file
        if data.startswith(LFS_POINTER_PREFIX):
            continue

        for family in find_embedded_families(data):
            print(f"{path}: embeds font {family or '(unknown family)'}")
            status = 1
    if status:
        print(
            "\nRive files must reference fonts instead of embedding them. In the Rive editor,"
            " set each font's export option to Referenced and re-export."
        )
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
