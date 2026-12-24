"""Shared pytest fixtures.

Qt keeps a parentless top-level widget (and its whole child tree) alive until it's explicitly
deleted, so across a long suite the windows built by each test accumulate. This autouse
fixture tears down leaked top-level widgets after every test, keeping each test's Qt work
proportional to what it created. (Ported from the sibling famc-liquid-foot-usb-editor repo.)
"""
import os
import pathlib

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES_DIR = pathlib.Path(__file__).resolve().parent / "fixtures"
REAL_DUMP_PATH = FIXTURES_DIR / "Pro 12-30-2009.syx"

requires_real_dump = pytest.mark.skipif(
    not REAL_DUMP_PATH.exists(),
    reason="real device dump fixture not present in this checkout",
)

try:
    from PySide6.QtWidgets import QApplication
except Exception:  # noqa: BLE001 -- non-Qt test runs still work without PySide6
    QApplication = None


@pytest.fixture(autouse=True)
def _destroy_leaked_widgets():
    yield
    if QApplication is None:
        return
    app = QApplication.instance()
    if app is None:
        return
    for w in list(app.topLevelWidgets()):
        w.close()
        w.deleteLater()
    app.processEvents()  # run the deferred-delete queue so the widgets are actually freed


@pytest.fixture
def real_dump_bytes() -> bytes:
    return REAL_DUMP_PATH.read_bytes()


@pytest.fixture(autouse=True)
def _private_ia_names(tmp_path, monkeypatch):
    """Never read or write the developer's own saved switch names."""
    from lflegacy.ui import ia_names

    monkeypatch.setattr(ia_names, "default_path", lambda: tmp_path / "ia_switch_names.json")
