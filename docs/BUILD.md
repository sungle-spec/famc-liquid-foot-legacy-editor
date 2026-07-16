# Building standalone packages

```
pip install -r requirements-dev.txt
pyinstaller packaging/lflegacy.spec
```

Output: a one-dir bundle in `dist/LFLegacyEditor` (wrapped into `LF Legacy Editor.app` on
macOS via the spec's `BUNDLE` step).

- **Linux → AppImage:** after the PyInstaller build, run `packaging/linux/make_appimage.sh`.
- **macOS:** the `.app` needs codesigning + notarization for distribution outside your own
  machine (Gatekeeper blocks unsigned apps by default).
- **Windows:** the `.exe` is unsigned; SmartScreen will warn on first run unless
  Authenticode-signed.

No reference material (manuals, real device dumps, decompiled JAR sources) is ever bundled —
`reference/` is gitignored and the app starts empty until you open a `.syx` or connect to a
device.

## CI

`.github/workflows/tests.yml` runs the full pytest suite headless (`QT_QPA_PLATFORM=offscreen`)
on Ubuntu, Windows, and macOS for every push/PR. It only runs tests — there is no release
bundling workflow in this repo yet (see the sibling `famc-liquid-foot-usb-editor` project for
the pattern this would follow: a separate builds repo checking this one out at a ref).
