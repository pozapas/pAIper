#!/usr/bin/env bash
# Builds dist/pAIper.app and dist/pAIper-<version>-macOS-arm64.dmg
#
# Requirements on the build Mac: uv (brew install uv) and Xcode command line tools
# (for iconutil / codesign / hdiutil, all part of macOS).
#
# Usage (from the repo root):   bash desktop/mac/build_mac_app.sh [version]
#
# Signing: by default the app is signed ad hoc, which is fine for your own Macs.
# To distribute it, set SIGN_ID="Developer ID Application: Your Name (TEAMID)" and
# NOTARY_PROFILE=<notarytool keychain profile> and the script signs + notarizes.
set -euo pipefail

VERSION="${1:-1.3.0}"
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$REPO/desktop/mac"
WORK="${WORK_DIR:-${TMPDIR:-/tmp}/paiper-mac-build}"
DIST="$REPO/dist"
APP="$WORK/pAIper.app"
C="$APP/Contents"
PYVER="3.12"

echo "==> Preparing $WORK"
rm -rf "$WORK"
mkdir -p "$C/MacOS" "$C/Resources" "$DIST"

echo "==> Python runtime (python-build-standalone via uv)"
uv python install "$PYVER" >/dev/null
PYEXE="$(uv python find --no-project "$PYVER")"
PYHOME="$(cd "$(dirname "$(python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$PYEXE")")/.." && pwd)"
cp -R "$PYHOME" "$C/Resources/runtime"
RT="$C/Resources/runtime/bin/python3"
# uv marks its managed Pythons "externally managed"; this runtime is private to the app.
find "$C/Resources/runtime/lib" -maxdepth 2 -name EXTERNALLY-MANAGED -delete || true

echo "==> Installing dependencies"
uv pip install --python "$RT" -r "$REPO/requirements.txt"

echo "==> Copying app"
mkdir -p "$C/Resources/app"
for item in app.py desktop_settings.py engine ui data docs .streamlit LICENSE; do
  [ -e "$REPO/$item" ] && cp -R "$REPO/$item" "$C/Resources/app/"
done
find "$APP" -name "__pycache__" -type d -prune -exec rm -rf {} +
cp "$HERE/launcher.py" "$C/Resources/launcher.py"

echo "==> Icon"
"$RT" "$HERE/make_icns.py" "$WORK/icon"
iconutil -c icns "$WORK/icon/pAIper.iconset" -o "$C/Resources/pAIper.icns"
cp "$WORK/icon/pAIper.png" "$C/Resources/pAIper.png"

echo "==> Bundle executable + Info.plist"
# The symlink makes macOS treat the Python process as pAIper.app (Dock name + icon).
ln -s "../Resources/runtime/bin/python$PYVER" "$C/MacOS/pAIper-python"
cat > "$C/MacOS/pAIper" <<'STUB'
#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$DIR/pAIper-python" "$DIR/../Resources/launcher.py" "$@"
STUB
chmod +x "$C/MacOS/pAIper"
cat > "$C/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>pAIper</string>
  <key>CFBundleDisplayName</key><string>pAIper</string>
  <key>CFBundleIdentifier</key><string>io.github.pozapas.paiper</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleExecutable</key><string>pAIper</string>
  <key>CFBundleIconFile</key><string>pAIper</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSArchitecturePriority</key><array><string>arm64</string></array>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.productivity</string>
</dict>
</plist>
PLIST

echo "==> Precompiling"
"$RT" -m compileall -q -j 0 "$C/Resources/app" "$C/Resources/runtime/lib" >/dev/null 2>&1 || true

echo "==> Signing"
# Files copied from OneDrive/iCloud carry Finder metadata that codesign rejects.
xattr -cr "$APP"
if [ -n "${SIGN_ID:-}" ]; then
  # Sign every Mach-O inside first, then the bundle, with the hardened runtime.
  find "$C/Resources/runtime" -type f \( -name "*.so" -o -name "*.dylib" -o -perm -u+x \) -print0 |
    xargs -0 -I{} sh -c 'file "{}" | grep -q Mach-O && codesign --force --timestamp --options runtime -s "$SIGN_ID" "{}"' || true
  codesign --force --timestamp --options runtime -s "$SIGN_ID" "$APP"
else
  codesign --force --deep -s - "$APP"
fi

echo "==> Disk image"
rm -rf "$DIST/pAIper.app"
cp -R "$APP" "$DIST/pAIper.app"
DMG="$DIST/pAIper-$VERSION-macOS-arm64.dmg"
rm -f "$DMG"
STAGE="$WORK/dmg"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "pAIper" -srcfolder "$STAGE" -ov -format UDZO "$DMG" >/dev/null

if [ -n "${SIGN_ID:-}" ] && [ -n "${NOTARY_PROFILE:-}" ]; then
  echo "==> Notarizing"
  codesign -s "$SIGN_ID" "$DMG"
  xcrun notarytool submit "$DMG" --keychain-profile "$NOTARY_PROFILE" --wait
  xcrun stapler staple "$DMG"
fi

echo "==> Done"
echo "    App: $DIST/pAIper.app"
echo "    DMG: $DMG"
