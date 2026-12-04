#!/usr/bin/env python3
"""Write ``docs/update/latest.json`` — the update feed the app checks first.

The manifest exists because ``api.github.com`` is often unreachable from
mainland China while the project's own domain (and jsDelivr) are not.  It also
lets mirror URLs be rotated without shipping a new build: the client trusts
only the SHA-256 digests, which come from the release's SHA256SUMS.txt.

    python packaging/make_update_manifest.py --tag v0.15.2
    python packaging/make_update_manifest.py            # latest release
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO = "peter9130/cut-macker"
API = f"https://api.github.com/repos/{REPO}"
HOME_URL = "https://cut-macker.zoogle.ltd"
PROXIES = ("https://ghfast.top/", "https://gh-proxy.com/", "https://ghproxy.net/")
USER_AGENT = "Cut-Macker-Manifest/1"
PACKAGE_SUFFIXES = (".dmg", ".zip", ".exe", ".tar.gz")


def fetch(url: str, accept: str = "application/vnd.github+json", gh_path: str | None = None) -> bytes:
    """urllib, then curl, then ``gh api``.

    Python builds without a CA bundle and TLS-inspecting networks both break
    plain urllib; curl usually works; ``gh`` is the last resort for maintainers
    behind restrictive networks.
    """
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return response.read()
    except Exception as exc:
        try:
            return subprocess.run(
                ["curl", "-fsSL", "--max-time", "120", "-A", USER_AGENT, "-H", f"Accept: {accept}", url],
                capture_output=True,
                check=True,
            ).stdout
        except Exception:
            if gh_path:
                try:
                    return subprocess.run(
                        ["gh", "api", gh_path, "-H", f"Accept: {accept}"],
                        capture_output=True,
                        check=True,
                    ).stdout
                except Exception:
                    pass
            raise exc


def mirror_urls(url: str) -> list[str]:
    return [url, *(prefix + url for prefix in PROXIES)]


def parse_checksums(text: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 64:
            result[Path(parts[1].lstrip("./")).name] = parts[0].lower()
    return result


def build_manifest(tag: str | None) -> dict:
    endpoint = "releases/latest" if not tag else f"releases/tags/{tag}"
    release = json.loads(fetch(f"{API}/{endpoint}", gh_path=f"repos/{REPO}/{endpoint}"))
    tag = str(release.get("tag_name") or "").strip()
    version = tag.lstrip("vV")
    assets = [a for a in release.get("assets", []) if a.get("name")]
    sums_asset = next((a for a in assets if a["name"] == "SHA256SUMS.txt"), None)
    checksums: dict[str, str] = {}
    checksum_urls: list[str] = []
    if sums_asset:
        checksum_urls = mirror_urls(sums_asset["browser_download_url"])
        checksums = parse_checksums(
            fetch(
                checksum_urls[0],
                accept="*/*",
                gh_path=f"repos/{REPO}/releases/assets/{sums_asset['id']}",
            ).decode("utf-8", "replace")
        )

    packages = []
    for asset in assets:
        name = asset["name"]
        if not name.endswith(PACKAGE_SUFFIXES):
            continue
        packages.append(
            {
                "name": name,
                "size": int(asset.get("size") or 0),
                "sha256": checksums.get(name),
                "urls": mirror_urls(asset["browser_download_url"]),
            }
        )

    return {
        "schema": 1,
        "version": version,
        "tag": tag,
        "name": release.get("name") or f"Cut-Macker {version}",
        "page_url": release.get("html_url") or f"https://github.com/{REPO}/releases/tag/{tag}",
        "home_url": HOME_URL,
        "notes": release.get("body") or "",
        "checksums": {"sha256sums": checksums, "urls": checksum_urls},
        "assets": packages,
    }


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tag", help="release tag (default: latest)")
    ap.add_argument("--output", type=Path, default=root / "docs/update/latest.json")
    args = ap.parse_args()

    manifest = build_manifest(args.tag)
    if not manifest["assets"]:
        print("no package assets in release — refusing to write", file=sys.stderr)
        return 1
    missing = [a["name"] for a in manifest["assets"] if not a["sha256"]]
    if missing:
        print(f"missing checksums for {missing} — refusing to write", file=sys.stderr)
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({len(manifest['assets'])} assets, version {manifest['version']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
