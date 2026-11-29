#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-run}"
APP_NAME="EvoCiv"
BUNDLE_ID="org.evociv.commandcenter"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACKAGE_DIR="$ROOT_DIR/apps/mac"
VERSION="$(sed -n '1p' "$ROOT_DIR/VERSION")"
BUILD="$(sed -n '2p' "$ROOT_DIR/VERSION")"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$BUILD" =~ ^[1-9][0-9]*$ ]] || {
  echo "VERSION must contain a dotted version and a positive build number." >&2
  exit 2
}
SOURCE="$(git -C "$ROOT_DIR" rev-parse --verify HEAD 2>/dev/null || true)"
SOURCE="${SOURCE:-${EVOCIV_SOURCE_REVISION:-unknown}}"
[[ "$SOURCE" == unknown || "$SOURCE" =~ ^[a-f0-9]{40}$ ]] || exit 2
CONFIGURATION=debug
OUTPUT_DIR="$ROOT_DIR/dist"
if [[ "$MODE" == "--bundle" ]]; then
  OUTPUT_DIR="${2:?Pass a directory for the staged app bundle.}"
  CONFIGURATION=release
fi
APP_BUNDLE="$OUTPUT_DIR/$APP_NAME.app"
CONTENTS="$APP_BUNDLE/Contents"
APP_BINARY="$CONTENTS/MacOS/$APP_NAME"
APP_PATTERN="^$(printf '%s' "$APP_BINARY" | sed 's/[][\\.^$*+?(){}|]/\\&/g')([[:space:]]|$)"

case "$MODE" in
  run|--debug|--logs|--telemetry|--verify|--bundle) ;;
  *)
    echo "Usage: $0 [run|--debug|--logs|--telemetry|--verify|--bundle DIRECTORY]" >&2
    exit 2
    ;;
esac

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "The SwiftUI Command Center requires macOS 14 or newer." >&2
  exit 1
fi

swift build --package-path "$PACKAGE_DIR" -c "$CONFIGURATION"
BUILD_BINARY="$(swift build --package-path "$PACKAGE_DIR" -c "$CONFIGURATION" --show-bin-path)/$APP_NAME"
if [[ "$MODE" != "--bundle" ]]; then
  /usr/bin/pkill -f "$APP_PATTERN" >/dev/null 2>&1 || true
fi
mkdir -p "$CONTENTS/MacOS"
cp "$BUILD_BINARY" "$APP_BINARY"
mkdir -p "$CONTENTS/Resources"
ICON_TMP="$(mktemp -d)"
trap 'rm -rf "$ICON_TMP"' EXIT
mkdir -p "$ICON_TMP/EvoCiv.iconset"
swift "$ROOT_DIR/script/draw_app_icon.swift" "$ICON_TMP/master.png"
for n in 16 32 128 256 512; do
  /usr/bin/sips -z "$n" "$n" "$ICON_TMP/master.png" --out "$ICON_TMP/EvoCiv.iconset/icon_${n}x${n}.png" >/dev/null
  /usr/bin/sips -z "$((n * 2))" "$((n * 2))" "$ICON_TMP/master.png" --out "$ICON_TMP/EvoCiv.iconset/icon_${n}x${n}@2x.png" >/dev/null
done
/usr/bin/iconutil -c icns "$ICON_TMP/EvoCiv.iconset" -o "$CONTENTS/Resources/EvoCiv.icns"

cat >"$CONTENTS/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>$APP_NAME</string>
  <key>CFBundleIdentifier</key><string>$BUNDLE_ID</string>
  <key>CFBundleName</key><string>$APP_NAME</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$BUILD</string>
  <key>EvoCivSourceRevision</key><string>$SOURCE</string>
  <key>CFBundleIconFile</key><string>EvoCiv.icns</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>14.0</string>
  <key>NSPrincipalClass</key><string>NSApplication</string>
</dict>
</plist>
PLIST

open_app() {
  /usr/bin/open -n "$APP_BUNDLE"
}

case "$MODE" in
  --bundle) ;;
  run) open_app ;;
  --debug) lldb -- "$APP_BINARY" ;;
  --logs|--telemetry)
    open_app
    /usr/bin/log stream --info --style compact --predicate "process == \"$APP_NAME\""
    ;;
  --verify)
    open_app
    sleep 2
    /usr/bin/pgrep -f "$APP_PATTERN" >/dev/null
    ;;
esac
