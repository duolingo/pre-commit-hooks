"""Tests for the rive-embedded-fonts hook."""

import contextlib
import io
import os
import unittest

from rive_embedded_fonts import find_embedded_families, main, read_rive_fonts

FIXTURES = os.path.dirname(os.path.abspath(__file__))


def fixture(filename):
    """Return the path of a fixture file."""
    return os.path.join(FIXTURES, filename)


def read(filename):
    """Return the bytes of a fixture file."""
    with open(fixture(filename), "rb") as file:
        return file.read()


def run(*filenames):
    """Return the exit status and output of the hook run on fixture files."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        status = main([fixture(f) for f in filenames])
    return status, output.getvalue()


class RiveEmbeddedFontsTest(unittest.TestCase):
    """Tests for rive_embedded_fonts."""

    def test_embedded(self):
        """Embedded fonts are reported with their path and family."""
        self.assertEqual(find_embedded_families(read("embedded.riv")), ["Test Sans", "Other Serif"])
        status, output = run("embedded.riv")
        self.assertEqual(status, 1)
        self.assertIn(f"{fixture('embedded.riv')}: embeds font Test Sans\n", output)
        self.assertIn(f"{fixture('embedded.riv')}: embeds font Other Serif\n", output)

    def test_referenced(self):
        """Referenced fonts pass."""
        self.assertEqual(read_rive_fonts(read("referenced.riv")), {1: None})
        self.assertEqual(run("referenced.riv"), (0, ""))

    def test_unparseable_falls_back_to_sfnt_scan(self):
        """Fonts in files whose records can't be read are found by scanning for sfnt data."""
        self.assertIsNone(read_rive_fonts(read("unparseable_embedded.riv")))
        status, output = run("unparseable_embedded.riv")
        self.assertEqual(status, 1)
        self.assertIn(f"{fixture('unparseable_embedded.riv')}: embeds font Fallback Sans\n", output)

    def test_mixed(self):
        """Any embedded font among several files fails."""
        status, output = run("referenced.riv", "embedded.riv")
        self.assertEqual(status, 1)
        self.assertNotIn("referenced.riv", output)

    def test_lfs_pointer(self):
        """Git LFS pointers are skipped."""
        self.assertEqual(run("lfs_pointer.riv"), (0, ""))

    def test_truncated(self):
        """Truncated files don't crash."""
        data = read("embedded.riv")
        for length in range(len(data)):
            find_embedded_families(data[:length])


if __name__ == "__main__":
    unittest.main()
