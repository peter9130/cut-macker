#!/usr/bin/env bash
# Build a self-contained Linux (one-dir) bundle and tar it up.
#
#   packaging/build_linux.sh 0.13.2
#
# Expects PyQt6 + PyInstaller to already be installed in the active Python.
set -euo pipefail

VERSION="${1:?usage: build_linux.sh <version>}"
ARCH="$(uname -m)"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

BUILD="$ROOT/build"
DIST="$ROOT/release"
NAME="Cut-Macker-${VERSION}-Linux-${ARCH}"

rm -rf "$BUILD/dist" "$BUILD/work"
mkdir -p "$BUILD" "$DIST"

python -m PyInstaller \
    --noconfirm --clean \
    --name Cut-Macker \
    --distpath "$BUILD/dist" \
    --workpath "$BUILD/work" \
    "$ROOT/run.py"

[ -x "$BUILD/dist/Cut-Macker/Cut-Macker" ] || { echo "PyInstaller output missing" >&2; exit 1; }

# GPL-3.0 requires the licence text to travel with the binaries.
cp "$ROOT/LICENSE" "$BUILD/dist/Cut-Macker/LICENSE.txt"

# Ship a launcher that documents the runtime libraries Qt needs.
cat > "$BUILD/dist/Cut-Macker/README.txt" <<'EOF'
Cut-Macker (Linux build)
========================

Run:  ./Cut-Macker

If the Qt platform plugin fails to load, install the usual desktop libraries:

  Debian/Ubuntu:
    sudo apt install libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 \
                     libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libdbus-1-3 \
                     libfontconfig1
  Fedora:
    sudo dnf install mesa-libGL libxkbcommon-x11 xcb-util-cursor \
                     xcb-util-wm xcb-util-keysyms dbus-libs fontconfig

Project files use the .cutm extension; STL export is binary STL.
EOF

rm -f "$DIST/$NAME.tar.gz"
tar -C "$BUILD/dist" -czf "$DIST/$NAME.tar.gz" Cut-Macker
echo "built $DIST/$NAME.tar.gz ($(du -h "$DIST/$NAME.tar.gz" | cut -f1))"
