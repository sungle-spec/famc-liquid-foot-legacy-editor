#!/usr/bin/env bash
# Turn the PyInstaller one-dir build (dist/LFLegacyEditor) into a portable AppImage.
#
#   packaging/linux/make_appimage.sh [VERSION]
#
# VERSION defaults to lflegacy.__version__. Output:
# dist/LFLegacyEditor-<VERSION>-x86_64.AppImage
# Requires: a prior `pyinstaller packaging/lflegacy.spec`, plus `appimagetool` on PATH or
# downloadable (the script fetches it if missing). Run from the repo root.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

VERSION="${1:-$(python -c 'import lflegacy; print(lflegacy.__version__)')}"
DIST="dist/LFLegacyEditor"
[ -d "$DIST" ] || { echo "error: $DIST not found — run pyinstaller first" >&2; exit 1; }

APPDIR="build/LFLegacyEditor.AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
cp -r "$DIST"/. "$APPDIR/usr/bin/"

install -m 0755 packaging/linux/AppRun "$APPDIR/AppRun"
cp packaging/linux/lflegacy.desktop "$APPDIR/lflegacy.desktop"

if [ -f packaging/icons/app.png ]; then
    cp packaging/icons/app.png "$APPDIR/lflegacy.png"
else
    echo "warning: packaging/icons/app.png missing — AppImage will have no icon" >&2
    : > "$APPDIR/lflegacy.png"
fi

TOOL="$(command -v appimagetool || true)"
if [ -z "$TOOL" ]; then
    TOOL="build/appimagetool"
    if [ ! -x "$TOOL" ]; then
        echo "downloading appimagetool…"
        curl -fsSL -o "$TOOL" \
          "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
        chmod +x "$TOOL"
    fi
fi

OUT="dist/LFLegacyEditor-${VERSION}-x86_64.AppImage"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" "$OUT"
echo "wrote $OUT"
