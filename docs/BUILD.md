# Building standalone packages

```
pip install -r requirements-dev.txt
pyinstaller packaging/lflegacy.spec
```

Output: a one-dir bundle in `dist/LFLegacyEditor` (wrapped into `LF Legacy Editor.app` on
macOS via the spec's `BUNDLE` step).

The app icon (`packaging/icons/app.{png,ico,icns}`) is generated, not hand-drawn — it's
committed so a plain `pyinstaller` build works with no extra step. Regenerate after a theme
change with:

```
pip install pillow   # only needed to (re)produce app.ico
QT_QPA_PLATFORM=offscreen python packaging/make_icons.py
```

`app.icns` is only produced when run on macOS (needs `iconutil`); `app.ico` only when Pillow
is installed. Missing outputs are skipped, never fatal — the spec's `_icon()` helper just
falls back to no icon for that platform.

Sanity-check any frozen build before shipping it — build the window head-less and exit,
without a real Python interpreter or source tree on hand (the whole point of a frozen
binary):

```
./dist/LFLegacyEditor/LFLegacyEditor --selftest        # Linux
dist\LFLegacyEditor\LFLegacyEditor.exe --selftest       # Windows
"./dist/LF Legacy Editor.app/Contents/MacOS/LFLegacyEditor" --selftest   # macOS
```

- **Linux → AppImage:** after the PyInstaller build, run `packaging/linux/make_appimage.sh`.
  It downloads fixed versions of `appimagetool` and the AppImage runtime and stops if either file's
  SHA-256 is wrong. The versions and hashes are at the top of the script.
- **macOS:** the `.app` is unsigned — Gatekeeper blocks it by default. Users need to
  right-click → Open the first time, or `xattr -d com.apple.quarantine "LF Legacy
  Editor.app"`. Distributing signed/notarized builds needs an Apple Developer cert, which
  isn't wired up here.
- **Windows:** the `.exe` is unsigned; SmartScreen will show "Windows protected your PC" —
  click "More info" → "Run anyway". Authenticode signing isn't wired up here either.
- **Linux:** the AppImage needs its execute bit set (`chmod +x LFLegacyEditor-*.AppImage`)
  before it will run; MIDI access may also need the user in the `dialout`/`audio` group
  depending on distro. It needs glibc 2.35 or newer (Ubuntu 22.04, Debian 12 or later).

No reference material (manuals, real device dumps, decompiled JAR sources) is ever bundled —
`reference/` is gitignored and the app starts empty until you open a `.syx` or connect to a
device.

## CI

- `.github/workflows/tests.yml` runs the full pytest suite headless
  (`QT_QPA_PLATFORM=offscreen`) on Ubuntu 24.04, Windows, and macOS for every push/PR.
- `.github/workflows/build.yml` builds the desktop bundle on all three OSes (PyInstaller
  can't cross-compile, so each OS builds its own), runs `--selftest` against the *frozen*
  binary on each, and packages: macOS → `.zip` of the `.app` (via `ditto`, which preserves
  the bundle's symlinks — plain `zip` doesn't), Windows → `.zip` of the one-dir folder,
  Linux → `.AppImage`. Every run's bundles are uploaded as workflow artifacts regardless of
  trigger.

The Linux bundle is built on Ubuntu 22.04, not 24.04, because an AppImage only runs on systems with at
least the glibc it was built against. GitHub retires that image on 17 April 2027; after that the
build has to move, and Ubuntu 22.04 and Debian 12 users will need to run from source.

### Updating the pinned packages

`requirements*.txt` give the oldest versions that should work. `constraints.txt` gives the exact ones
CI and releases use; to match them locally, add `-c constraints.txt` to `pip install` on Python 3.12.
Nothing updates them automatically:

1. Remove `-c constraints.txt` from both workflows in a pull request. CI then installs the newest versions.
2. Copy the versions from the "Successfully installed" line of all three jobs into `constraints.txt`.
3. Put `-c constraints.txt` back, and run the *build* workflow with `release_tag` empty before merging.

### Cutting a release

1. Bump `lflegacy/__init__.py`'s `__version__` and merge to `main`.
2. Either push a tag `vX.Y.Z` matching that version, or run *Actions → build → Run workflow*
   with `release_tag: vX.Y.Z`.
3. The `release` job in `build.yml` re-verifies `vX.Y.Z == lflegacy.__version__` at that ref
   (fails loudly if they've drifted), generates a combined `SHA256SUMS.txt`, and publishes a
   GitHub Release with all three bundles attached.

Running the workflow via `workflow_dispatch` with `release_tag` left empty just builds and
uploads artifacts — no Release, no tag needed.
