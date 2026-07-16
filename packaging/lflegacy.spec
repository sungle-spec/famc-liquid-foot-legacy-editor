# PyInstaller spec for the Liquid Foot Pro/Junior Legacy Editor (PySide6 desktop app).
#
# Build a standalone, no-terminal app:
#   pip install pyinstaller
#   pyinstaller packaging/lflegacy.spec          # run from the repo root
# Output: a one-dir bundle in dist/LFLegacyEditor (wrapped into "LF Legacy Editor.app" on macOS).
#
# No reference data is bundled — the app starts empty until the user opens a .syx or pulls a
# dump from a connected device. The manuals/decompiled-JAR/real-dump material in reference/ is
# private, gitignored, and never shipped (see docs/LEGACY_PROTOCOL.md).
#
# REMAINING MANUAL STEPS (need the target OS + a signing identity):
#   - macOS: codesign + notarize the .app (else Gatekeeper blocks it).
#   - Windows: optionally Authenticode-sign the .exe (else SmartScreen warns).
#   - This whole editor is untested on real hardware -- see README.md.

import os
import re
import sys

block_cipher = None
ROOT = os.path.abspath(os.getcwd())


def _read_version() -> str:
    init = os.path.join(ROOT, "lflegacy", "__init__.py")
    with open(init, encoding="utf-8") as fh:
        m = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', fh.read())
    return m.group(1) if m else "0.0.0"


VERSION = _read_version()


def _icon() -> str | None:
    icons = os.path.join(ROOT, "packaging", "icons")
    name = {"win32": "app.ico", "darwin": "app.icns"}.get(sys.platform, "app.png")
    path = os.path.join(icons, name)
    return path if os.path.exists(path) else None


ICON = _icon()

# No USB-serial path on this device family (see docs/LEGACY_PROTOCOL.md) -- only the MIDI
# backend needs a hidden-import hint.
hiddenimports = [
    "rtmidi",
    "mido.backends.rtmidi",
]

a = Analysis(
    [os.path.join(ROOT, "packaging", "entry.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (os.path.join(ROOT, "LICENSE"), "."),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="LFLegacyEditor",
    console=False,
    disable_windowed_traceback=False,
    icon=ICON,
)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name="LFLegacyEditor")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="LF Legacy Editor.app",
        icon=ICON,
        bundle_identifier="com.sungle.lf-legacy-editor",
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
        },
    )
