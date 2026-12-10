#!/bin/bash
# Construit dist/Situation.app et dist/Situation-mac.zip (exécutable sur Linux ou macOS).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
VERSION="$(git -C "$ROOT" describe --tags --always 2>/dev/null || echo dev)"
OUT="$ROOT/dist"; APP="$OUT/Situation.app"
rm -rf "$APP" "$OUT/Situation-mac.zip"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app"

install -m 755 "$ROOT/packaging/macos/launcher.sh" "$APP/Contents/MacOS/Situation"
cp "$ROOT/docs/INSTALL_MAC.md" "$OUT/LISEZMOI.md"
cp -R "$ROOT/app.py" "$ROOT/situation" "$ROOT/requirements.txt" "$ROOT/.streamlit" "$APP/Contents/Resources/app/"
find "$APP" -name __pycache__ -prune -exec rm -rf {} +
[ -f "$ROOT/packaging/macos/Situation.icns" ] && cp "$ROOT/packaging/macos/Situation.icns" "$APP/Contents/Resources/"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Situation</string>
  <key>CFBundleDisplayName</key><string>Situation financière</string>
  <key>CFBundleIdentifier</key><string>fr.situation.app</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleExecutable</key><string>Situation</string>
  <key>CFBundleIconFile</key><string>Situation</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>LSUIElement</key><true/>
</dict></plist>
PLIST

# zip en conservant les droits d'exécution (ditto sur Mac, zip ailleurs)
cd "$OUT"
if command -v ditto >/dev/null; then mkdir -p pkg && cp -R Situation.app LISEZMOI.md pkg/ && ditto -c -k pkg Situation-mac.zip && rm -rf pkg
else zip -qry Situation-mac.zip Situation.app LISEZMOI.md; fi
echo "OK : $OUT/Situation-mac.zip"
