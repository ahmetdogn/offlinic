#!/usr/bin/env bash
# Build Offlinic.app: a double-clickable macOS app (Dock icon, own microphone permission) that runs
# this checkout's .venv. Built per Mac (it contains this checkout's absolute path), so it is not in
# git. scripts/setup.sh calls this at the end.
#
#   scripts/make_app.sh              # -> ./Offlinic.app
#   scripts/make_app.sh --install    # also link it into ~/Applications (Launchpad / Spotlight)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/Offlinic.app"
VERSION="$(git -C "$ROOT" describe --always 2>/dev/null || echo dev)"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$ROOT/assets/brand/offlinic.icns" "$APP/Contents/Resources/offlinic.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Offlinic</string>
  <key>CFBundleDisplayName</key><string>Offlinic</string>
  <key>CFBundleIdentifier</key><string>dev.offlinic.app</string>
  <key>CFBundleExecutable</key><string>Offlinic</string>
  <key>CFBundleIconFile</key><string>offlinic</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>${VERSION}</string>
  <key>CFBundleVersion</key><string>${VERSION}</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.medical</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSUIElement</key><true/>
  <key>LSArchitecturePriority</key><array><string>arm64</string></array>
  <key>NSMicrophoneUsageDescription</key>
  <string>Offlinic nimmt Sprachnachrichten auf und transkribiert sie lokal auf diesem Mac. Nichts verlässt das Gerät.</string>
</dict>
</plist>
PLIST

# Launcher: a tiny compiled program (scripts/launcher.c) that stays the PARENT of Python, so macOS
# attributes the microphone to Offlinic.app (a script that exec()s Python would hand the permission
# to python.org's Python, which declares no microphone use, and macOS would silently refuse).
# Logs (no message content) go to ~/Library/Logs/Offlinic.log.
xcrun clang -arch arm64 -O2 -Wall -o "$APP/Contents/MacOS/Offlinic" \
  -DOFFLINIC_ROOT="\"$ROOT\"" "$ROOT/scripts/launcher.c"
chmod 755 "$APP/Contents/MacOS/Offlinic"

# "Forgot PIN?": tiny helper that asks macOS for Touch ID or the Mac password (scripts/deviceauth.m,
# LocalAuthentication, offline). Lives in the venv, not in git; without it the reset is simply offered not.
if [[ -d "$ROOT/.venv/bin" ]]; then
  xcrun clang -arch arm64 -O2 -Wall -fobjc-arc -framework Foundation -framework LocalAuthentication \
    -o "$ROOT/.venv/bin/offlinic-deviceauth" "$ROOT/scripts/deviceauth.m" \
    && codesign --force --sign - "$ROOT/.venv/bin/offlinic-deviceauth" >/dev/null 2>&1 \
    || echo "note: Touch ID helper not built (PIN reset via Touch ID unavailable)"
fi

# Ad-hoc signature: gives macOS a stable identity for the microphone permission.
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || echo "note: codesign failed (app still works)"
touch "$APP"  # refresh Finder's icon cache

if [[ "${1:-}" == "--install" ]]; then
  mkdir -p "$HOME/Applications"
  ln -sfn "$APP" "$HOME/Applications/Offlinic.app"
  echo "linked: ~/Applications/Offlinic.app"
fi
echo "built: $APP  (double-click it, or drag it to the Dock)"
