"""Pure updater helpers (network-free)."""

from __future__ import annotations

import unittest

from cutmacker.updater import (
    UpdateInfo,
    _expected_checksum,
    checksum_for,
    is_newer,
    mirror_urls,
    select_asset,
    update_from_manifest,
    version_tuple,
)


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

    def _manifest(self, version="0.16.0", sha="b" * 64):
        return {
            "schema": 1,
            "version": version,
            "tag": f"v{version}",
            "name": f"Cut-Macker {version}",
            "page_url": f"https://github.com/x/y/releases/tag/v{version}",
            "notes": "notes",
            "checksums": {"urls": ["https://example.com/SHA256SUMS.txt"]},
            "assets": [
                {
                    "name": f"Cut-Macker-{version}-macOS-arm64.zip",
                    "size": 123,
                    "sha256": sha,
                    "urls": ["https://github.com/a.zip", "https://ghfast.top/https://github.com/a.zip"],
                },
                {
                    "name": f"Cut-Macker-{version}-Windows-x64-Setup.exe",
                    "size": 456,
                    "sha256": sha,
                    "urls": ["https://github.com/b.exe"],
                },
            ],
        }

    def test_manifest_parsing(self):
        info = update_from_manifest(self._manifest(), current="0.15.0", system="darwin", machine="arm64")
        self.assertIsNotNone(info)
        self.assertEqual(info.version, "0.16.0")
        self.assertEqual(info.asset_name, "Cut-Macker-0.16.0-macOS-arm64.zip")
        self.assertEqual(info.asset_size, 123)
        self.assertEqual(len(info.urls), 2)
        self.assertEqual(info.sha256, "b" * 64)
        self.assertEqual(info.checksum_urls, ("https://example.com/SHA256SUMS.txt",))

    def test_manifest_picks_windows_installer(self):
        info = update_from_manifest(self._manifest(), current="0.15.0", system="win32", machine="AMD64")
        self.assertEqual(info.asset_name, "Cut-Macker-0.16.0-Windows-x64-Setup.exe")

    def test_manifest_no_update_when_current(self):
        self.assertIsNone(update_from_manifest(self._manifest(), current="0.16.0", system="darwin", machine="arm64"))
        self.assertIsNone(update_from_manifest({"version": "0.1.0", "assets": []}, current="0.15.0"))

    def test_manifest_rejects_unknown_schema(self):
        data = self._manifest()
        data["schema"] = 0
        self.assertIsNone(update_from_manifest(data, current="0.15.0", system="darwin", machine="arm64"))

    def test_manifest_sha_avoids_checksum_download(self):
        info = update_from_manifest(self._manifest(), current="0.15.0", system="darwin", machine="arm64")
        self.assertEqual(_expected_checksum(info), "b" * 64)

    def test_mirror_urls(self):
        urls = mirror_urls("https://github.com/x/y.zip")
        self.assertEqual(urls[0], "https://github.com/x/y.zip")
        self.assertTrue(all(u.startswith("https://gh") for u in urls[1:]))
        self.assertEqual(mirror_urls(""), ())

    def test_checksum_parse(self):
        digest = "a" * 64
        text = digest + "  ./Cut-Macker-0.15.0-macOS-arm64.zip\n" + "0" * 64 + "  other.zip\n"
        self.assertEqual(checksum_for(text, "Cut-Macker-0.15.0-macOS-arm64.zip"), digest)
        self.assertIsNone(checksum_for(text, "missing.zip"))


if __name__ == "__main__":
    unittest.main()
