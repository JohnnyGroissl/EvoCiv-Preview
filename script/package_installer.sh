#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODE="${1:---local}"
DIST="${EVOCIV_DIST_DIR:-$ROOT/dist}"
VERSION="$(sed -n '1p' "$ROOT/VERSION")"
BUILD="$(sed -n '2p' "$ROOT/VERSION")"
BUNDLE_ID=org.evociv.commandcenter
ARCHIVE="cpython-3.11.18+20261124-aarch64-apple-darwin-install_only_stripped.tar.gz"
DIGEST="e9840948169972436f80241773458cdb95923a639f652c01bdc3f1066e45f113"

if [[ "$(uname -sm)" != "Darwin arm64" ]]; then
  echo "An Apple Silicon Mac is required to build the EvoCiv installer." >&2
  exit 1
fi

case "$MODE" in
  --local)
    PACKAGE="EvoCiv-$VERSION-$BUILD-arm64-UNSIGNED.pkg"
    ;;
  --distribution)
    : "${EVOCIV_APP_IDENTITY:?Set the Developer ID Application identity.}"
    : "${EVOCIV_INSTALLER_IDENTITY:?Set the Developer ID Installer identity.}"
    : "${EVOCIV_NOTARY_PROFILE:?Set the notarytool keychain profile name.}"
    [[ "$EVOCIV_APP_IDENTITY" == "Developer ID Application: "* &&
       "$EVOCIV_INSTALLER_IDENTITY" == "Developer ID Installer: "* ]] || {
      echo "Both Apple Developer ID certificate types are required." >&2
      exit 2
    }
    app_team="${EVOCIV_APP_IDENTITY##* (}"
    installer_team="${EVOCIV_INSTALLER_IDENTITY##* (}"
    [[ "$app_team" =~ ^[A-Z0-9]{10}\)$ && "$app_team" == "$installer_team" ]] || {
      echo "Both identities must include the same Apple team ID in parentheses." >&2
      exit 2
    }
    identities="$(security find-identity -v)"
    [[ "$identities" == *"\"$EVOCIV_APP_IDENTITY\""* && "$identities" == *"\"$EVOCIV_INSTALLER_IDENTITY\""* ]] || {
      echo "The configured Developer ID identities are unavailable in the keychain." >&2
      exit 2
    }
    xcrun notarytool history --keychain-profile "$EVOCIV_NOTARY_PROFILE" >/dev/null
    git -C "$ROOT" rev-parse --verify HEAD >/dev/null
    git -C "$ROOT" diff --quiet HEAD -- || {
      echo "Commit tracked changes before building for distribution." >&2
      exit 2
    }
    PACKAGE="EvoCiv-$VERSION-$BUILD-arm64.pkg"
    ;;
  *)
    echo "Usage: $0 [--local|--distribution]" >&2
    exit 2
    ;;
esac

mkdir -p "$DIST"
STAGING="$(mktemp -d "$DIST/.evociv-build.XXXXXX")"
trap 'rm -rf "$STAGING"' EXIT
[[ ! -e "$DIST/$PACKAGE" && ! -e "$DIST/$PACKAGE.sha256" ]] || {
  echo "That build already exists. Use another output directory or advance VERSION." >&2
  exit 2
}

"$ROOT/script/build_and_run.sh" --bundle "$STAGING/bundle"
APP="$STAGING/bundle/EvoCiv.app"
RESOURCES="$APP/Contents/Resources"
mkdir -p "$RESOURCES/prototype"
cp "$ROOT/LICENSE" "$ROOT/NOTICE" "$ROOT/THIRD_PARTY_NOTICES.md" "$RESOURCES/"
ditto "$ROOT/third_party" "$RESOURCES/ThirdParty"
cp "$ROOT/prototype/"{lab,desktop_snapshot,installed_setup,fast_research,fast_data,fast_worker,grounded_audit,learning_data,learning_worker,three_loop,public_benchmark,civilization,compute_trial,evolution_policy,v7_lab,v7_data,v7_public,v7_review,v7_regrade,v7_school,v7_repair,v7_order_audit,v7_desktop,v8_civilization}.py "$RESOURCES/prototype/"

if [[ -n "${EVOCIV_INPUT_DIR:-}" ]]; then
  PYTHON_ARCHIVE="$EVOCIV_INPUT_DIR/$ARCHIVE"
  pip_sources=(--no-index --find-links "$EVOCIV_INPUT_DIR/wheels")
else
  PYTHON_ARCHIVE="$STAGING/$ARCHIVE"
  curl --fail --location --retry 3 --output "$PYTHON_ARCHIVE" \
    "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/$ARCHIVE"
  pip_sources=(--index-url https://pypi.org/simple)
fi
printf '%s  %s\n' "$DIGEST" "$PYTHON_ARCHIVE" | shasum -a 256 -c -
tar -xzf "$PYTHON_ARCHIVE" -C "$RESOURCES"
PYTHON="$RESOURCES/python/bin/python3.11"
LOCK="$ROOT/prototype/installer-lock-arm64.txt"
mkdir -p "$STAGING/wheels"
"$PYTHON" -I -m pip --isolated --disable-pip-version-check download --require-hashes --no-deps \
  --only-binary=:all: --platform macosx_14_0_arm64 "${pip_sources[@]}" \
  --dest "$STAGING/wheels" --requirement "$LOCK"
"$PYTHON" -I -m pip --isolated --disable-pip-version-check install --require-hashes --no-deps \
  --no-compile --no-index --only-binary=:all: --find-links "$STAGING/wheels" --requirement "$LOCK"
"$PYTHON" -I -m pip --isolated --disable-pip-version-check check
# The package is a fixed application runtime. Build-only tooling and its bundled
# bootstrap wheels would add unused, separately vulnerable code to the installer.
"$PYTHON" -I -m pip --isolated --disable-pip-version-check uninstall -y pip setuptools
rm -rf "$RESOURCES/python/lib/python3.11/ensurepip"
# pip generated these launchers with absolute staging shebangs. The app runs its
# own scripts or Python modules directly through the embedded interpreter.
find "$RESOURCES/python/bin" -maxdepth 1 ! -type d ! -name python ! -name python3 ! -name python3.11 -delete

/usr/libexec/PlistBuddy -c "Add :EvoCivBundledRuntime bool true" "$APP/Contents/Info.plist"
find "$RESOURCES" -name '__pycache__' -type d -prune -exec rm -rf '{}' +
cp "$LOCK" "$RESOURCES/"
printf '%s  %s\n' "$DIGEST" "$ARCHIVE" > "$RESOURCES/python-archive.sha256"
xcodebuild -version > "$RESOURCES/build-toolchain.txt"
"$PYTHON" -I -B "$ROOT/script/inspect_runtime.py" "$APP" "$RESOURCES/runtime-inventory.json" "$STAGING/native-code"
"$ROOT/script/smoke_installed_runtime.sh" "$APP"

if [[ "$MODE" == "--distribution" ]]; then
  signing=(--sign "$EVOCIV_APP_IDENTITY" --options runtime --timestamp)
else
  signing=(--sign -)
fi
while IFS= read -r native; do
  codesign --force "${signing[@]}" "$APP/$native"
  codesign --verify --strict "$APP/$native"
done < "$STAGING/native-code"
codesign --force "${signing[@]}" "$APP"
codesign --verify --deep --strict --verbose "$APP"
"$ROOT/script/smoke_installed_runtime.sh" "$APP"

notarize() {
  local result=0 status
  xcrun notarytool submit "$1" --keychain-profile "$EVOCIV_NOTARY_PROFILE" \
    --wait --timeout 30m --output-format plist > "$STAGING/notary.plist" || result=$?
  status="$(/usr/libexec/PlistBuddy -c 'Print :status' "$STAGING/notary.plist" 2>/dev/null || true)"
  if [[ "$result" != 0 || "$status" != Accepted ]]; then
    echo "Apple notarization did not complete with an accepted result (${status:-unavailable})." >&2
    /usr/libexec/PlistBuddy -c 'Print :id' "$STAGING/notary.plist" 2>/dev/null >&2 || true
    return 1
  fi
}
if [[ "$MODE" == "--distribution" ]]; then
  ditto -c -k --keepParent "$APP" "$STAGING/EvoCiv.zip"
  notarize "$STAGING/EvoCiv.zip"
  xcrun stapler staple "$APP"
  xcrun stapler validate "$APP"
  /usr/bin/syspolicy_check distribution "$APP"
fi

cat > "$STAGING/components.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><array><dict>
  <key>RootRelativeBundlePath</key><string>EvoCiv.app</string>
  <key>BundleIsRelocatable</key><false/>
  <key>BundleIsVersionChecked</key><true/>
  <key>BundleHasStrictIdentifier</key><true/>
  <key>BundleOverwriteAction</key><string>upgrade</string>
</dict></array></plist>
PLIST
pkgbuild --root "$STAGING/bundle" --component-plist "$STAGING/components.plist" \
  --identifier "$BUNDLE_ID" --version "$BUILD" --install-location /Applications "$STAGING/component.pkg"

cat >"$STAGING/Distribution.xml" <<PLIST
<?xml version="1.0" encoding="utf-8"?>
<installer-gui-script minSpecVersion="2">
  <title>EvoCiv</title>
  <options customize="never" require-scripts="false" hostArchitectures="arm64"/>
  <allowed-os-versions><os-version min="14.0"/></allowed-os-versions>
  <domains enable_localSystem="true" enable_currentUserHome="false" enable_anywhere="false"/>
  <choices-outline><line choice="app"/></choices-outline>
  <choice id="app" visible="false"><pkg-ref id="$BUNDLE_ID"/></choice>
  <pkg-ref id="$BUNDLE_ID" version="$BUILD">component.pkg</pkg-ref>
</installer-gui-script>
PLIST

product_options=(--distribution "$STAGING/Distribution.xml" --package-path "$STAGING")
if [[ "$MODE" == "--distribution" ]]; then
  product_options+=(--sign "$EVOCIV_INSTALLER_IDENTITY" --timestamp)
fi
productbuild "${product_options[@]}" "$STAGING/$PACKAGE"
if [[ "$MODE" == "--distribution" ]]; then
  notarize "$STAGING/$PACKAGE"
  xcrun stapler staple "$STAGING/$PACKAGE"
  xcrun stapler validate "$STAGING/$PACKAGE"
  pkgutil --check-signature "$STAGING/$PACKAGE"
  /usr/sbin/spctl --assess --type install --verbose=2 "$STAGING/$PACKAGE"
fi
(
  cd "$STAGING"
  shasum -a 256 "$PACKAGE" > "$PACKAGE.sha256"
  shasum -a 256 -c "$PACKAGE.sha256"
)
mv -n "$STAGING/$PACKAGE" "$DIST/$PACKAGE"
mv -n "$STAGING/$PACKAGE.sha256" "$DIST/$PACKAGE.sha256"
