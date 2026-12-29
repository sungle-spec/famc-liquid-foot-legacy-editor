"""MainWindow device-transfer wiring: per-record transfer buttons (synchronous) and
full-dump pull/push (backgrounded via TransferRunner/QThread). A lightweight FakeSession
stands in for DeviceSession -- these tests exercise the UI plumbing, not comms internals
(those are covered by test_device_session.py / test_protocol.py)."""
from __future__ import annotations

import pytest

from lflegacy.codec.dump import Dump
from lflegacy.codec.frame import Frame
from lflegacy.ui.app import MainWindow

pytest.importorskip("PySide6")


class FakeSession:
    """Mimics the DeviceSession surface MainWindow calls, entirely in-process."""

    def __init__(self):
        self.pushed: list[Frame] = []
        self.pull_record_calls: list[tuple[int, int]] = []
        self.missing: list[tuple[int, int]] = []

    def pull_record(self, type_: int, rec_num: int) -> Frame:
        self.pull_record_calls.append((type_, rec_num))
        from lflegacy.codec.frame import TYPE_LAYOUT

        nv = (TYPE_LAYOUT[type_].wire_sizes[0] - TYPE_LAYOUT[type_].data_off - 5) // 2
        values = [0] * nv
        if type_ == 1:  # Preset: stamp a recognizable name so tests can assert on it
            values[:16] = [ord(c) for c in "From Device".ljust(16)]
        return Frame.new(type_, rec_num=rec_num, values=values)

    def push_record(self, frame: Frame) -> None:
        self.pushed.append(frame)

    def pull_type(self, type_: int, rec_nums: list[int], **_kw) -> list[Frame]:
        return [self.pull_record(type_, n) for n in rec_nums]

    def push_frames(self, frames: list[Frame], **_kw) -> None:
        self.pushed.extend(frames)

    def pull_full_dump(self, **_kw):
        return Dump(frames=[Frame.new(5, rec_num=0, values=[0] * 37)])

    def push_full_dump(self, dump, **_kw) -> None:
        self.pushed.extend(f for f in dump.frames if isinstance(f, Frame))

    def read_back_compare(self, frame: Frame) -> bool:
        return frame.values == [0] * len(frame.values)


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    return win


def test_failed_connect_closes_the_midi_ports(window, qtbot, monkeypatch):
    closed = []

    class BoomTransport:
        def __init__(self, out_name, in_name):
            self.out_name, self.in_name = out_name, in_name

        def close(self):
            closed.append(True)

        def send(self, data):
            pass

        def read_one_frame(self, overall_timeout=3.0):
            return b""

        def flush_input(self):
            pass

    monkeypatch.setattr("lflegacy.ui.app.MidiTransport", BoomTransport)
    window._on_connect_requested("OUT", "IN")
    qtbot.waitUntil(lambda: window._runner is None, timeout=2000)
    assert closed == [True]
    assert window._session is None


def test_transfer_without_connection_warns(window, monkeypatch):
    warned = []
    monkeypatch.setattr(
        "lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: warned.append(a)
    )
    window._on_transfer(window.preset_tab, "from")
    assert len(warned) == 1


def test_from_device_updates_current_preset(window, monkeypatch):
    window.new_file()
    window._session = FakeSession()
    window._on_transfer(window.preset_tab, "from")
    assert window.preset_tab.header.name.text().strip() == "From Device"
    assert window._dirty is True


def test_to_device_sends_current_preset(window, monkeypatch):
    window.new_file()
    session = FakeSession()
    window._session = session
    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.question", lambda *a, **k: __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.Yes)
    window._on_transfer(window.preset_tab, "to")
    assert len(session.pushed) == 1
    assert session.pushed[0].type == 1
    assert session.pushed[0].rec_num == 0


def test_send_advisory_shown_once(window, monkeypatch):
    window.new_file()
    session = FakeSession()
    window._session = session
    from PySide6.QtWidgets import QMessageBox

    calls = []
    monkeypatch.setattr(
        "lflegacy.ui.app.QMessageBox.question",
        lambda *a, **k: (calls.append(1), QMessageBox.Yes)[1],
    )
    window._on_transfer(window.preset_tab, "to")
    window._on_transfer(window.preset_tab, "to")
    assert len(calls) == 1  # advisory only shown once per session
    assert len(session.pushed) == 2


def test_send_advisory_declined_blocks_send(window, monkeypatch):
    window.new_file()
    session = FakeSession()
    window._session = session
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.question", lambda *a, **k: QMessageBox.No)
    window._on_transfer(window.preset_tab, "to")
    assert len(session.pushed) == 0


def test_pull_full_dump_via_background_thread(window, qtbot):
    window.new_file()
    window._session = FakeSession()
    window.pull_full_dump()
    qtbot.waitUntil(lambda: window._runner is None, timeout=2000)
    assert window._dump.counts().get(5) == 1


def test_verify_current_record_matching(window, monkeypatch):
    window.new_file()
    window._session = FakeSession()
    frame = window.preset_tab.current_frame()
    frame.values = [0] * len(frame.values)  # matches FakeSession.read_back_compare's all-zero check
    informed = []
    warned = []
    monkeypatch.setattr(
        "lflegacy.ui.app.QMessageBox.information", lambda *a, **k: informed.append(a)
    )
    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: warned.append(a))
    window.verify_current_record()
    assert warned == []
    assert len(informed) == 1
    assert "Verified" in informed[0][1]


def test_verify_current_record_mismatch(window, monkeypatch):
    window.new_file()
    window._session = FakeSession()
    # Blank preset name ("NO PRESET") differs from FakeSession's all-zero reply.
    warned = []
    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: warned.append(a))
    window.verify_current_record()
    assert len(warned) == 1
    assert "Mismatch" in warned[0][1]


def test_verify_without_connection_warns(window, monkeypatch):
    warned = []
    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.warning", lambda *a, **k: warned.append(a))
    window.verify_current_record()
    assert len(warned) == 1


def test_push_full_dump_via_background_thread(window, qtbot, monkeypatch):
    window.new_file()
    session = FakeSession()
    window._session = session
    from PySide6.QtWidgets import QMessageBox

    monkeypatch.setattr("lflegacy.ui.app.QMessageBox.question", lambda *a, **k: QMessageBox.Yes)
    window.push_full_dump()
    qtbot.waitUntil(lambda: window._runner is None, timeout=2000)
    assert len(session.pushed) == 576  # blank rig: 252+100+20+64+140, no Config
