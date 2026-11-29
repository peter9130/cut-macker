"""Pure updater helpers (network-free)."""

from __future__ import annotations

import unittest

from cutmacker.updater import checksum_for, is_newer, select_asset, version_tuple


class UpdaterTests(unittest.TestCase):
    def test_version_compare(self):
        self.assertEqual(version_tuple("v1.2.3"), (1, 2, 3))
        self.assertTrue(is_newer("v0.15.1", "0.15.0"))
        self.assertFalse(is_newer("v0.15.0", "0.15.0"))
        self.assertFalse(is_newer("v0.14.9", "0.15.0"))

    def test_asset_selection(self):
        assets = [
            {"name": "Cut-Macker-0.15.0-macOS-arm64.zip"},
            {"name": "Cut-Macker-0.15.0-macOS-x86_64.zip"},
            {"name": "Cut-Macker-0.15.0-Windows-x64-Setup.exe"},
            {"name": "Cut-Macker-0.15.0-Linux-x86_64.tar.gz"},
            {"name": "SHA256SUMS.txt"},
        ]
        self.assertEqual(select_asset(assets, "darwin", "arm64")["name"], "Cut-Macker-0.15.0-macOS-arm64.zip")
        self.assertEqual(select_asset(assets, "darwin", "x86_64")["name"], "Cut-Macker-0.15.0-macOS-x86_64.zip")
        self.assertEqual(select_asset(assets, "win32", "x86_64")["name"], "Cut-Macker-0.15.0-Windows-x64-Setup.exe")
        self.assertEqual(select_asset(assets, "linux", "x86_64")["name"], "Cut-Macker-0.15.0-Linux-x86_64.tar.gz")

    def test_checksum_parse(self):
        digest = "a" * 64
        text = digest + "  ./Cut-Macker-0.15.0-macOS-arm64.zip\n" + "0" * 64 + "  other.zip\n"
        self.assertEqual(checksum_for(text, "Cut-Macker-0.15.0-macOS-arm64.zip"), digest)
        self.assertIsNone(checksum_for(text, "missing.zip"))


if __name__ == "__main__":
    unittest.main()
