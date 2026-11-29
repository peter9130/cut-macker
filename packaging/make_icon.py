#!/usr/bin/env python3
"""Render the Cut-Macker icon to PNG / ICO for packaging.

Uses QImage (not QPixmap) so it runs headless in CI without a GUI session.

    python packaging/make_icon.py --png build/icon_1024.png --ico build/Cut-Macker.ico
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cutmacker.appicon import app_icon_image  # noqa: E402

ICNS_SIZES = (16, 32, 128, 256, 512)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--png", type=Path, help="write a 1024 px PNG here")
    ap.add_argument("--ico", type=Path, help="write a multi-size Windows .ico here")
    ap.add_argument("--size", type=int, default=1024, help="PNG edge length (default 1024)")
    ap.add_argument("--iconset", type=Path, help="also write a macOS .iconset directory")
    args = ap.parse_args()

    if not (args.png or args.ico or args.iconset):
        ap.error("nothing to do: pass --png, --ico and/or --iconset")

    if args.png:
        args.png.parent.mkdir(parents=True, exist_ok=True)
        image = app_icon_image(args.size)
        if not image.save(str(args.png), "PNG"):
            ap.error(f"failed to write {args.png}")
        print(f"png   {args.png} ({args.size}px)")

    if args.iconset:
        args.iconset.mkdir(parents=True, exist_ok=True)
        for base in ICNS_SIZES:
            for scale, suffix in ((1, ""), (2, "@2x")):
                edge = base * scale
                name = f"icon_{base}x{base}{suffix}.png"
                app_icon_image(edge).save(str(args.iconset / name), "PNG")
        print(f"iconset {args.iconset}")

    if args.ico:
        args.ico.parent.mkdir(parents=True, exist_ok=True)
        try:
            from PIL import Image
        except ImportError:
            ap.error("Pillow is required for --ico (pip install pillow)")
        image = app_icon_image(1024)
        tmp = args.ico.with_suffix(".tmp.png")
        image.save(str(tmp), "PNG")
        with Image.open(tmp) as im:
            im.save(args.ico, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        tmp.unlink()
        print(f"ico   {args.ico}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
