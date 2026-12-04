#!/usr/bin/env bash
# Build a self-contained, ad-hoc signed macOS .app bundle and zip it.
#
#   packaging/build_macos.sh 0.13.2 [arm64|x86_64]
#
# Expects PyQt6 + PyInstaller to already be installed in the active Python.
set -euo pipefail

VERSION="${1:?usage: build_macos.sh <version> [arch]}"
ARCH="${2:-$(uname -m)}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

BUILD="$ROOT/build"
DIST="$ROOT/release"
NAME="Cut-Macker-${VERSION}-macOS-${ARCH}"

rm -rf "$BUILD/Cut-Macker.iconset" "$BUILD/Cut-Macker.icns" "$BUILD/dist" "$BUILD/work"
mkdir -p "$BUILD" "$DIST"

python packaging/make_icon.py --png "$BUILD/icon_1024.png" --iconset "$BUILD/Cut-Macker.iconset"
iconutil -c icns "$BUILD/Cut-Macker.iconset" -o "$BUILD/Cut-Macker.icns"

python -m PyInstaller \
    --noconfirm --clean --windowed \
    --name Cut-Macker \
    --icon "$BUILD/Cut-Macker.icns" \
    --osx-bundle-identifier com.cutmacker.design \
    --distpath "$BUILD/dist" \
    --workpath "$BUILD/work" \
    "$ROOT/run.py"

APP="$BUILD/dist/Cut-Macker.app"
[ -d "$APP" ] || { echo "PyInstaller did not produce $APP" >&2; exit 1; }

# PyInstaller leaves the bundle at 0.0.0 unless the spec says otherwise;
# stamp the real version before signing so Finder / About show it.
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${VERSION}" "$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion ${VERSION}" "$APP/Contents/Info.plist" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Add :CFBundleVersion string ${VERSION}" "$APP/Contents/Info.plist"

# GPL-3.0 requires the licence text to travel with the binaries.
cp "$ROOT/LICENSE" "$APP/Contents/Resources/LICENSE.txt"

# Ad-hoc signature: keeps Gatekeeper's "damaged" dialog away; not notarized.
codesign --force --deep --sign - "$APP"
codesign --verify --deep --strict "$APP"

rm -f "$DIST/$NAME.zip"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$DIST/$NAME.zip"
echo "built $DIST/$NAME.zip ($(du -h "$DIST/$NAME.zip" | cut -f1))"

# Disk image with the usual "drag the app onto Applications" layout.
STAGE="$BUILD/dmg"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/Cut-Macker.app"
cp "$ROOT/LICENSE" "$STAGE/LICENSE.txt"
ln -s /Applications "$STAGE/Applications"

rm -f "$DIST/$NAME.dmg"
create_dmg() {
    hdiutil create \
        -volname "Cut-Macker ${VERSION}" \
        -srcfolder "$STAGE" \
        -fs HFS+ \
        -format UDZO \
        -ov -quiet \
        "$DIST/$NAME.dmg"
}
# hdiutil occasionally fails on a fresh runner ("Resource busy" while the
# disk-images helper is still starting); retry a couple of times.
if ! create_dmg; then
    rm -f "$DIST/$NAME.dmg"
    sleep 5
    if ! create_dmg; then
        rm -f "$DIST/$NAME.dmg"
        echo "retrying without explicit filesystem" >&2
        hdiutil create -volname "Cut-Macker ${VERSION}" -srcfolder "$STAGE" -format UDZO -ov -quiet "$DIST/$NAME.dmg"
    fi
fi
hdiutil verify -quiet "$DIST/$NAME.dmg"
echo "built $DIST/$NAME.dmg ($(du -h "$DIST/$NAME.dmg" | cut -f1))"
