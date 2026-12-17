"""Tests for the audit-riv hook."""

import contextlib
import io
import os
import struct
import tempfile
import unittest

from audit_riv import find_embedded_families, main

# Start of a `.riv` file: fingerprint, major and minor versions, file ID, and empty table of
# contents
RIV_HEADER = b"RIVE\x07\x00\x01\x00"


def make_font(family):
    """Return a minimal sfnt font with the given family name."""
    raw = family.encode("utf-16-be")
    tables = {
        b"cmap": bytes(4),
        b"head": bytes(54),
        b"maxp": bytes(6),
        b"name": struct.pack(">9H", 0, 1, 18, 3, 1, 0x409, 1, len(raw), 0) + raw,
    }
    directory = struct.pack(">IHHHH", 0x00010000, len(tables), 0, 0, 0)
    body = b""
    for tag, table in tables.items():
        directory += struct.pack(">4sIII", tag, 0, 12 + 16 * len(tables) + len(body), len(table))
        body += table + bytes(-len(table) % 4)
    return directory + body


def run(files):
    """Return the exit status and output of the hook run on {filename: bytes}."""
    with tempfile.TemporaryDirectory() as root:
        for filename, data in files.items():
            with open(os.path.join(root, filename), "wb") as file:
                file.write(data)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = main([os.path.join(root, f) for f in files])
    return status, output.getvalue().replace(root + os.sep, "")


class AuditRivTest(unittest.TestCase):
    """Tests for audit_riv."""

    def test_embedded(self):
        """Each embedded font family is reported once with the file's path."""
        data = RIV_HEADER + make_font("Test Sans") + make_font("Test Sans") + make_font("Serif")
        status, output = run({"a.riv": data})
        self.assertEqual(status, 1)
        self.assertEqual(
            output.splitlines()[:3],
            ['a.riv: embeds font "Test Sans"', 'a.riv: embeds font "Serif"', ""],
        )

    def test_referenced(self):
        """Files without font data pass."""
        self.assertEqual(run({"a.riv": RIV_HEADER + b"Test Sans"}), (0, ""))

    def test_mixed(self):
        """Any embedded font among several files fails."""
        status, output = run({"a.riv": RIV_HEADER, "b.riv": RIV_HEADER + make_font("Test Sans")})
        self.assertEqual(status, 1)
        self.assertNotIn("a.riv", output)

    def test_lfs_pointer(self):
        """Git LFS pointers pass."""
        pointer = b"version https://git-lfs.github.com/spec/v1\noid sha256:0\nsize 1\n"
        self.assertEqual(run({"a.riv": pointer}), (0, ""))

    def test_truncated(self):
        """Truncated fonts don't crash."""
        data = RIV_HEADER + make_font("Test Sans")
        for length in range(len(data)):
            find_embedded_families(data[:length])


if __name__ == "__main__":
    unittest.main()
