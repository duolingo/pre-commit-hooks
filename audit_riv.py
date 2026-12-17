#!/usr/bin/env python3
"""Check the given `.riv` files for problems, print each one, and exit 1 if there are any.

Currently checks for embedded fonts, which Rive files should reference instead.
"""

import re
import struct
import sys

# sfnt version tags that open every TrueType and OpenType font file. Match them with a lookahead
# since a match that consumed bytes could hide one that overlaps it, e.g. `\x00\x01\x00` before a
# font's own `\x00\x01\x00\x00`
_SFNT_SIGNATURE = re.compile(rb"(?=\x00\x01\x00\x00|OTTO|true)")

# Tables that _read_font_family requires before treating bytes as a font
_REQUIRED_TABLES = {b"cmap", b"head", b"maxp", b"name"}


def _read_font_family(data, offset):
    """Return the family name of the sfnt font at offset, or None if there's no font there."""
    try:
        # Read the table directory, rejecting anything that isn't a whole font
        num_tables = int.from_bytes(data[offset + 4 : offset + 6], "big")
        directory = data[offset + 12 : offset + 12 + 16 * num_tables]
        if not 4 <= num_tables <= 64 or len(directory) < 16 * num_tables:
            return None
        tables = {r[0]: (offset + r[2], r[3]) for r in struct.iter_unpack(">4sIII", directory)}
        if not tables.keys() >= _REQUIRED_TABLES or any(
            o + n > len(data) for o, n in tables.values()
        ):
            return None

        # Read the name records, preferring the typographic family (16) over the legacy one (1)
        name_offset = tables[b"name"][0]
        _, count, strings = struct.unpack(">HHH", data[name_offset : name_offset + 6])
        names = {}
        for platform, _, _, name_id, length, start in struct.iter_unpack(
            ">6H", data[name_offset + 6 : name_offset + 6 + 12 * count]
        ):
            start += name_offset + strings
            # Unicode and Windows platform names are UTF-16, and Mac ones are single-byte
            names.setdefault(
                name_id,
                data[start : start + length].decode(
                    "utf-16-be" if platform in (0, 3) else "latin-1", "replace"
                ),
            )
    except struct.error:
        return None
    return names.get(16, names.get(1, ""))


def find_embedded_families(data):
    """Return the family name of each font that a `.riv` file's bytes embed, without duplicates."""
    # Rive stores each embedded font as sfnt data, and stores no font data for referenced fonts
    return list(
        dict.fromkeys(
            family
            for m in _SFNT_SIGNATURE.finditer(data)
            if (family := _read_font_family(data, m.start())) is not None
        )
    )


def main(paths):
    """Print each problem in the given `.riv` files and return 1 if there are any."""
    status = 0
    for path in paths:
        with open(path, "rb") as file:
            families = find_embedded_families(file.read())
        for family in families:
            print(f"{path}: embeds font", f'"{family}"' if family else "(unknown family)")
            status = 1
    if status:
        print(
            "\nRive files must reference fonts instead of embedding them. In the Rive editor,"
            " set each font's export option to Referenced and re-export."
        )
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
