#!/usr/bin/env bash
# Turn the PyInstaller one-dir build (dist/LFLegacyEditor) into a portable AppImage.
#
#   packaging/linux/make_appimage.sh [VERSION]
#
# VERSION defaults to lflegacy.__version__. Output:
# dist/LFLegacyEditor-<VERSION>-x86_64.AppImage
# Requires: a prior `pyinstaller packaging/lflegacy.spec`. Run from the repo root.
#
# appimagetool and the runtime it embeds are pinned by version and SHA-256, and kept in build/.
# An appimagetool already on PATH is ignored, so every build uses the same one. To upgrade, change
# the version and hash together; GitHub shows each file's SHA-256 on its release page.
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

APPIMAGETOOL_VERSION="1.9.1"
APPIMAGETOOL_SHA256="ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0"
RUNTIME_VERSION="20251108"
RUNTIME_SHA256="2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d"

matches() { echo "$2  $1" | sha256sum -c - >/dev/null 2>&1; }

# fetch_pinned URL DEST SHA256 -- DEST only ever holds a file whose hash has been checked.
fetch_pinned() {
    local url="$1" dest="$2" sha="$3"
    if [ -f "$dest" ] && matches "$dest" "$sha"; then return; fi
    echo "downloading $url"
    curl -fsSL --retry 3 -o "$dest.part" "$url"
    if ! matches "$dest.part" "$sha"; then
        rm -f "$dest.part"
        echo "error: SHA-256 mismatch for $url (expected $sha)" >&2
        exit 1
    fi
    chmod +x "$dest.part"
    mv -f "$dest.part" "$dest"
}

TOOL="build/appimagetool"
fetch_pinned \
  "https://github.com/AppImage/appimagetool/releases/download/${APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage" \
  "$TOOL" "$APPIMAGETOOL_SHA256"
RUNTIME="build/runtime-x86_64"
fetch_pinned \
  "https://github.com/AppImage/type2-runtime/releases/download/${RUNTIME_VERSION}/runtime-x86_64" \
  "$RUNTIME" "$RUNTIME_SHA256"

OUT="dist/LFLegacyEditor-${VERSION}-x86_64.AppImage"
# Without --runtime-file, appimagetool downloads the runtime from its own `continuous` release.
ARCH=x86_64 "$TOOL" --appimage-extract-and-run --runtime-file "$RUNTIME" "$APPDIR" "$OUT"
echo "wrote $OUT"
