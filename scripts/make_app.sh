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
  <key>LSArchitecturePriority</key><array><string>arm64</string></array>
  <key>NSMicrophoneUsageDescription</key>
  <string>Offlinic nimmt Sprachnachrichten auf und transkribiert sie lokal auf diesem Mac. Nichts verlässt das Gerät.</string>
</dict>
</plist>
PLIST

# Launcher: run this checkout's venv. Logs (no message content) go to ~/Library/Logs/Offlinic.log.
cat > "$APP/Contents/MacOS/Offlinic" <<LAUNCH
#!/bin/bash
ROOT="$ROOT"
LOG="\$HOME/Library/Logs/Offlinic.log"
if [[ ! -x "\$ROOT/.venv/bin/python" || ! -f "\$ROOT/app/main.py" ]]; then
  /usr/bin/osascript -e 'display alert "Offlinic is not set up" message "Run scripts/setup.sh in the Offlinic folder first (or the folder was moved: run scripts/make_app.sh again)." as critical'
  exit 1
fi
cd "\$ROOT" || exit 1
umask 077
# python.org's Python is universal2: force arm64, or a script-launched bundle may start it under
# Rosetta (x86_64) and the arm64-only wheels (llama.cpp, pydantic-core, ...) fail to load.
exec /usr/bin/arch -arm64 "\$ROOT/.venv/bin/python" -m app.main "\$@" >>"\$LOG" 2>&1
LAUNCH
chmod 755 "$APP/Contents/MacOS/Offlinic"

# Ad-hoc signature: gives macOS a stable identity for the microphone permission.
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || echo "note: codesign failed (app still works)"
touch "$APP"  # refresh Finder's icon cache

if [[ "${1:-}" == "--install" ]]; then
  mkdir -p "$HOME/Applications"
  ln -sfn "$APP" "$HOME/Applications/Offlinic.app"
  echo "linked: ~/Applications/Offlinic.app"
fi
echo "built: $APP  (double-click it, or drag it to the Dock)"
