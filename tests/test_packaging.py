"""make_appimage.sh must never run a downloaded tool whose SHA-256 it hasn't confirmed."""
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

LINUX = pathlib.Path(__file__).resolve().parent.parent / "packaging" / "linux"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not shutil.which("bash") or not shutil.which("sha256sum"),
    reason="needs bash and sha256sum",
)


def _executable(path, text):
    path.write_text(text)
    path.chmod(0o755)


@pytest.mark.parametrize("stale_copy", [False, True], ids=["fresh", "stale-copy-in-build"])
def test_wrong_checksum_stops_the_build(tmp_path, stale_copy):
    shutil.copytree(LINUX, tmp_path / "packaging" / "linux")
    (tmp_path / "dist" / "LFLegacyEditor").mkdir(parents=True)
    (tmp_path / "build").mkdir()
    ran = tmp_path / "ran"
    tool = f"#!/bin/sh\ntouch '{ran}'\n"
    if stale_copy:  # e.g. left by the older script, which fetched the `continuous` build
        _executable(tmp_path / "build" / "appimagetool", tool)

    stubs = tmp_path / "stubs"
    stubs.mkdir()
    _executable(stubs / "appimagetool", tool)  # one on PATH must not be used either
    (tmp_path / "tampered").write_text(tool)
    _executable(
        stubs / "curl",
        "#!/bin/sh\nwhile [ \"$1\" != -o ]; do shift; done\n"
        f"cp '{tmp_path / 'tampered'}' \"$2\"\n",
    )

    result = subprocess.run(
        ["bash", str(tmp_path / "packaging" / "linux" / "make_appimage.sh"), "0.0.0"],
        env={**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"},
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode != 0
    assert "SHA-256 mismatch" in result.stderr
    assert not ran.exists()
    assert not list((tmp_path / "build").glob("*.part"))
