"""FirmwareLoaderDialog arming logic, and the app-level confirmation gate before it opens.
Never exercises a real send -- that's covered by test_firmware.py against FakeTransport."""
from __future__ import annotations

import pytest

from lflegacy.ui.app import MainWindow
from lflegacy.ui.firmware_dialog import CONFIRM_PHRASE, FirmwareLoaderDialog

pytest.importorskip("PySide6")


def _write_plausible_image(tmp_path):
    body = bytes((i % 0x10) for i in range(500))
    data = bytes([0xF0]) + body + bytes([0xF7])
    path = tmp_path / "fw.syx"
    path.write_bytes(data)
    return path


@pytest.fixture
def dialog(qtbot):
    d = FirmwareLoaderDialog()
    qtbot.addWidget(d)
    return d


def test_flash_button_disabled_initially(dialog):
    assert dialog.flash.isEnabled() is False


def test_flash_button_disabled_without_image(dialog):
    dialog.port.addItem("Fake MIDI Out")
    for cb in dialog.checks:
        cb.setChecked(True)
    dialog.confirm.setText(CONFIRM_PHRASE)
    dialog.rearm()
    assert dialog.flash.isEnabled() is False


def test_flash_button_arms_only_when_everything_confirmed(dialog, tmp_path):
    path = _write_plausible_image(tmp_path)
    dialog.rep = __import__("lflegacy.firmware", fromlist=["validate_image"]).validate_image(path)
    dialog._image = path.read_bytes()
    dialog.report.setPlainText("ok")
    dialog.override.setVisible(True)
    dialog.port.addItem("Fake MIDI Out")

    dialog.rearm()
    assert dialog.flash.isEnabled() is False  # override + checks + phrase all still missing

    dialog.override.setChecked(True)
    dialog.rearm()
    assert dialog.flash.isEnabled() is False  # checklist not ticked yet

    for cb in dialog.checks:
        cb.setChecked(True)
    dialog.rearm()
    assert dialog.flash.isEnabled() is False  # phrase not typed yet

    dialog.confirm.setText(CONFIRM_PHRASE)
    dialog.rearm()
    assert dialog.flash.isEnabled() is True

    # Un-ticking any single checklist item disarms it again.
    dialog.checks[0].setChecked(False)
    dialog.rearm()
    assert dialog.flash.isEnabled() is False


def test_wrong_confirm_phrase_does_not_arm(dialog, tmp_path):
    path = _write_plausible_image(tmp_path)
    import lflegacy.firmware as F

    dialog.rep = F.validate_image(path)
    dialog._image = path.read_bytes()
    dialog.override.setVisible(True)
    dialog.override.setChecked(True)
    dialog.port.addItem("Fake MIDI Out")
    for cb in dialog.checks:
        cb.setChecked(True)
    dialog.confirm.setText("flash")  # wrong case
    dialog.rearm()
    assert dialog.flash.isEnabled() is False


def test_implausible_image_never_arms(dialog, tmp_path):
    path = tmp_path / "tiny.syx"
    path.write_bytes(b"\xf0\xf7")
    import lflegacy.firmware as F

    dialog.rep = F.validate_image(path)
    dialog._image = None  # choose_file() would leave this unset for an implausible image
    dialog.port.addItem("Fake MIDI Out")
    dialog.override.setChecked(True)
    for cb in dialog.checks:
        cb.setChecked(True)
    dialog.confirm.setText(CONFIRM_PHRASE)
    dialog.rearm()
    assert dialog.flash.isEnabled() is False


# --- app-level gate ------------------------------------------------------------------------


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    return win


def test_open_firmware_loader_declined_does_not_open_dialog(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: QMessageBox.Cancel)
    opened = []
    monkeypatch.setattr(
        "lflegacy.ui.app.FirmwareLoaderDialog",
        lambda *a, **k: opened.append(1) or pytest.fail("dialog should not have been constructed"),
    )
    window.open_firmware_loader()
    assert opened == []


def test_open_firmware_loader_confirmed_opens_dialog(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: QMessageBox.Yes)
    created = []

    class _FakeDialog:
        def __init__(self, parent=None):
            created.append(parent)

        def exec(self):
            return None

    monkeypatch.setattr("lflegacy.ui.app.FirmwareLoaderDialog", _FakeDialog)
    window.open_firmware_loader()
    assert created == [window]
