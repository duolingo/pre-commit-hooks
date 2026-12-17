#!/usr/bin/env python3
"""Write the `.riv` fixtures that test_rive_embedded_fonts.py checks.

Run from this directory: python3 make_fixtures.py
"""

import struct


def varuint(value):
    """Return value encoded as LEB128."""
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def make_font(family, weight=400):
    """Return a minimal sfnt font with the given family name and weight class."""
    strings = [(1, family), (5, "Version 1.000")]
    encoded = [s.encode("utf-16-be") for _, s in strings]
    records = b""
    offset = 0
    for (name_id, _), raw in zip(strings, encoded):
        records += struct.pack(">HHHHHH", 3, 1, 0x409, name_id, len(raw), offset)
        offset += len(raw)
    name = struct.pack(">HHH", 0, len(strings), 6 + len(records)) + records + b"".join(encoded)
    os2 = bytearray(64)
    os2[4:6] = weight.to_bytes(2, "big")
    tables = {
        b"OS/2": bytes(os2),
        b"cmap": bytes(4),
        b"head": bytes(54),
        b"maxp": bytes(6),
        b"name": name,
    }
    directory = struct.pack(">IHHHH", 0x00010000, len(tables), 0, 0, 0)
    body = b""
    offset = 12 + 16 * len(tables)
    for tag, table in tables.items():
        directory += struct.pack(">4sIII", tag, 0, offset + len(body), len(table))
        body += table + bytes(-len(table) % 4)
    return directory + body


# Property keys and their field types: varuint (0), bytes (1)
FIELD_TYPES = {203: 1, 204: 0, 212: 1}


def make_riv(records, field_types=FIELD_TYPES):
    """Return a `.riv` with the given [(record type, [(property key, value)])]."""
    out = b"RIVE" + varuint(7) + varuint(0) + varuint(1)
    keys = list(field_types)
    out += b"".join(varuint(k) for k in keys) + varuint(0)
    for n in range(0, len(keys), 4):
        word = 0
        for m, key in enumerate(keys[n : n + 4]):
            word |= field_types[key] << (2 * m)
        out += word.to_bytes(4, "little")
    for record, properties in records:
        out += varuint(record)
        for key, value in properties:
            out += varuint(key)
            if isinstance(value, int):
                out += varuint(value)
            else:
                out += varuint(len(value)) + value
        out += varuint(0)
    return out


BACKBOARD = (23, [])
ARTBOARD = (1, [])


def font_asset(asset_id, name):
    """Return a font asset record."""
    return (141, [(203, name.encode()), (204, asset_id)])


def contents(data):
    """Return a file asset contents record."""
    return (106, [(212, data)])


FIXTURES = {
    "embedded.riv": [
        BACKBOARD,
        font_asset(1, "Test Sans"),
        contents(make_font("Test Sans")),
        font_asset(2, "Other Serif"),
        contents(make_font("Other Serif", 700)),
        ARTBOARD,
    ],
    "referenced.riv": [BACKBOARD, font_asset(1, "Test Sans"), ARTBOARD],
    # A property missing from the table of contents stops record parsing before the font, so
    # detection falls back to scanning for sfnt data
    "unparseable_embedded.riv": [
        BACKBOARD,
        (999, [(999, 0)]),
        font_asset(1, "Fallback Sans"),
        contents(make_font("Fallback Sans")),
        ARTBOARD,
    ],
}

if __name__ == "__main__":
    for filename, records in FIXTURES.items():
        with open(filename, "wb") as file:
            file.write(make_riv(records))
