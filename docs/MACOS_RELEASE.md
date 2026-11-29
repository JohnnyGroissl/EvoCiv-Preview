# EvoCiv V8.2 macOS packaging for maintainers

The [GitHub source preview](../README.md#build-the-mac-app) builds
on each contributor’s Mac. This guide applies when preparing a downloadable
macOS installer.

## Install, upgrade and recover

Use an Apple Silicon Mac. The declared minimum is macOS 14.0. Consult the
release QA record for the OS and memory configurations actually tested.
Allow at least 10 GB of free storage for installation, model downloads and
initial experiments. An administrator account is required for a system-wide
package install. The bundled app contains CPython 3.11 and the MLX runtime.
Initial model or dataset downloads use an internet connection. Training,
evaluations using cached inputs, and citizen inference run on the Mac.

For a signed release, compare the published SHA-256 checksum with the download,
then open the package in Installer. It installs `/Applications/EvoCiv.app`.
Finder can open the installed app after installation. A package with UNSIGNED
in its name is for local build verification. Default Gatekeeper trust for a public prebuilt installer requires a
Developer ID-signed and notarized package.

To upgrade, finish or stop active research, quit EvoCiv and back up the
workspace shown in Settings. Install the newer build over the previous app.
The package replaces the application bundle. The default workspace lives
outside it, at `~/Library/Application Support/EvoCiv`. A source checkout
usually keeps data in `prototype/state`. To use existing state, open
**Settings → Choose workspace…** and select its state directory. Keep
workspace backups at the original path where practical because some
older reports store absolute checkpoint paths.

If the workspace fails to connect, use **Retry** or choose a writable
workspace. If the bundled runtime is missing, reinstall the app. After a
failed model download, check your internet connection and free space and
start the operation again. If a cached model fails verification, quit the
app and move only the reported model directory somewhere safe before
retrying. Existing research reports, cities and adapters stay in their
workspace. Activity shows the worker’s error, output and saved report.
A Stop request interrupts the current worker at a safety check and keeps
completed reports and checkpoints.

To uninstall, stop any job, quit EvoCiv and move `EvoCiv.app` from
Applications to the Trash. Keep the workspace and its backups to preserve
your city, reports, adapters and models. Delete or move the workspace
separately only when you intend to remove or archive that data.

Report ordinary bugs through the repository’s Issues when available. Include
the app version and build from Settings, macOS version, hardware and steps
to reproduce. Review logs and remove personal paths, prompt text or other
private details before sharing. Report security issues privately using
[the security policy](../SECURITY.md). Preview support is best effort.

## Build and verify

Build on a native arm64 Mac with Xcode. Use the recorded Xcode version when
reproducing a release. `VERSION` contains a marketing version followed by a
strictly increasing build number. Advance the build for every replacement.
Git HEAD is embedded in the application when a checkout is available.

```bash
./script/package_installer.sh --local
(cd dist && shasum -a 256 -c EvoCiv-0.3.0-30002-arm64-UNSIGNED.pkg.sha256)
pkgutil --check-signature dist/EvoCiv-0.3.0-30002-arm64-UNSIGNED.pkg
```

The local package contains an ad hoc app signature for Apple Silicon and an
unsigned installer. Keep it local. For an offline build, set `EVOCIV_INPUT_DIR`
to a directory containing the pinned Python archive and a `wheels/` directory
filled from `prototype/installer-lock-arm64.txt`. Every wheel and the Python
archive are verified by hash. `EVOCIV_DIST_DIR` selects the output directory.
These inputs make the payload rebuildable. Xcode, installer generation,
signatures and Apple tickets can change the resulting bytes. Checksum the
final package after all signing and stapling.

The installer targets the system Applications directory. Use a disposable
Apple Silicon Mac installation or VM volume for end-to-end install and
upgrade QA. Test the old installer, create a city and sample records, then
upgrade, verify the bundle and check user data byte-for-byte. Use a new user
account for fresh-start QA. During engineering QA, launch the executable
with an absolute `EVOCIV_STATE` environment override and confirm the path in
Settings before any operations. Use a copy of any pre-seeded model cache.

## Developer ID and notarization

The Apple Developer Program team needs **Developer ID Application** and
**Developer ID Installer** identities with their private keys available
in the signing Mac’s keychain. Set `EVOCIV_APP_IDENTITY` and
`EVOCIV_INSTALLER_IDENTITY` to their complete public identity names. Set
`EVOCIV_NOTARY_PROFILE` to the name of the keychain profile provisioned with
Apple’s `xcrun notarytool store-credentials` workflow. Use interactive
credential entry or the team’s approved secure method. The signing script
checks profile access with `notarytool history`.

```bash
./script/package_installer.sh --distribution
(cd dist && shasum -a 256 -c EvoCiv-0.3.0-30002-arm64.pkg.sha256)
pkgutil --check-signature dist/EvoCiv-0.3.0-30002-arm64.pkg
xcrun stapler validate dist/EvoCiv-0.3.0-30002-arm64.pkg
spctl --assess --type install --verbose=2 dist/EvoCiv-0.3.0-30002-arm64.pkg
```

The script signs internal Mach-O code before the app, enables hardened
runtime and secure timestamps, notarizes and staples the app, then signs,
notarizes and staples the enclosing installer. If Apple rejects a
submission, retrieve its report with
`xcrun notarytool log SUBMISSION_ID --keychain-profile PROFILE`. Complete
download/quarantine tests with default Gatekeeper settings and run clean
install, first model download, inference, training, Stop and an upgrade
using the actual signed package before publishing. Keep the final checksum,
dependency inventory, deployment build information and test results.

[Apple Developer ID certificates](https://developer.apple.com/help/account/certificates/create-developer-id-certificates) ·
[Apple notarization requirements](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
