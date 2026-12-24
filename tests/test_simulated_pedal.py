"""Our comms against a simulated pedal: in memory for speed, then over real OS MIDI ports."""
import threading

import pytest
from PySide6.QtWidgets import QMessageBox

from lflegacy.codec.dump import Dump
from lflegacy.comms import protocol as P
from lflegacy.comms.errors import Cancelled, NoReply
from lflegacy.comms.transport import MidiTransport
from lflegacy.model import wrap
from lflegacy.ui.app import MainWindow
from lflegacy.ui.device_session import DeviceSession

from .simulated_pedal import SimulatedPedal

FAST = P.Timing(0, 0, 0.01, 0.01, 0.01)


class DirectTransport:
    """A SimulatedPedal on the other end of an ideal cable."""

    def __init__(self, pedal):
        self.pedal, self.inbox = pedal, []

    def send(self, data):
        self.inbox += self.pedal.handle(data)

    def read_one_frame(self, overall_timeout=3.0):
        return self.inbox.pop(0) if self.inbox else b""

    def flush_input(self):
        self.inbox.clear()

    def close(self):
        pass


def session(**trouble) -> DeviceSession:
    s = DeviceSession(DirectTransport(SimulatedPedal.filled(**trouble)), timing=FAST)
    s.info = P.DeviceInfo(1, 90, False)
    return s


# --- one record --------------------------------------------------------------------------------


def test_damaged_reply_is_read_again():
    s = session(corrupt={0})
    frame = s.pull_record(1, 4)
    assert frame.checksum_ok and wrap(frame).name.strip() == "T1 #5"


def test_consistently_odd_checksum_is_accepted_but_flagged():
    frame = session(corrupt={0, 1}).pull_record(1, 4)
    assert not frame.checksum_ok


def test_wrong_record_is_never_accepted():
    assert session(misnumber={0}).pull_record(1, 4).rec_num == 4
    with pytest.raises(NoReply, match="asked for record 5 but was sent 6"):
        session(misnumber={0, 1}).pull_record(1, 4)


def test_our_own_request_echoed_back_is_ignored():
    s = session(echo=True)
    assert s.connect().fw_minor == 90
    assert s.pull_record(3, 63).rec_num == 63


# --- whole rig ---------------------------------------------------------------------------------


def test_full_read_then_full_write_reproduces_the_rig():
    a, b = session(), session()
    dump = a.pull_full_dump()
    assert a.missing == [] and len(dump.frames) == 577
    b.transport.pedal.records.clear()
    b.push_full_dump(dump)
    key = lambda p: {k: f.values for k, f in p.records.items()}
    assert key(b.transport.pedal) == key(a.transport.pedal)
    assert b.transport.pedal.rejected == 0


def test_lost_records_are_reported():
    s = session(ignore={10, 11})  # both attempts at the 11th record
    assert len(s.pull_full_dump().frames) == 576
    assert s.missing == [(1, 10)]


def test_pedal_that_dies_partway_raises_quickly():
    s = session(ignore=set(range(100, 99999)))
    with pytest.raises(NoReply, match="stopped answering"):
        s.pull_full_dump()
    assert len(s.transport.pedal.received) < 110


def test_cancel_stops_a_full_read():
    s, stop = session(), threading.Event()
    with pytest.raises(Cancelled):
        s.pull_full_dump(cancel_event=stop, progress_cb=lambda done, *_: done == 50 and stop.set())
    assert len(s.transport.pedal.received) == 50


# --- in the window -----------------------------------------------------------------------------


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.new_file()
    return win


def _pull(window, qtbot, s):
    window._session = s
    window.pull_full_dump()
    qtbot.waitUntil(lambda: window._runner is None, timeout=8000)


def test_failed_full_read_leaves_the_open_file_alone(window, qtbot, monkeypatch):
    said = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a: said.append(a[2]))
    before = window._dump.to_bytes()
    _pull(window, qtbot, session(ignore=set(range(100, 99999))))
    assert window._dump.to_bytes() == before and not window._dirty
    assert "stopped answering" in said[0] and "hasn't been changed" in said[0]


@pytest.mark.parametrize("answer,replaced", [(QMessageBox.Cancel, False), (QMessageBox.Yes, True)])
def test_partial_full_read_asks_first(window, qtbot, monkeypatch, answer, replaced):
    asked = []
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or answer)
    before = window._dump
    _pull(window, qtbot, session(ignore={10, 11}))
    assert "Couldn't read Preset 11." in asked[0]
    assert (window._dump is not before) == replaced


def test_full_read_shows_the_unit_not_the_old_file(window, qtbot):
    window._path = "/somewhere/old.syx"
    _pull(window, qtbot, session())
    assert window._path is None and window._dirty  # Save must not overwrite old.syx
    assert window.preset_tab.header.name.text().strip() == "T1 #1"


# --- real operating-system MIDI ports ------------------------------------------------------------


@pytest.fixture
def virtual():
    pytest.importorskip("rtmidi")
    from .virtual_pedal import VirtualPedal

    try:
        port = VirtualPedal(SimulatedPedal.filled())
    except Exception as e:  # noqa: BLE001 -- Windows, or Linux without ALSA
        pytest.skip(f"no virtual MIDI ports here: {e}")
    transport = MidiTransport(port.out_name, port.in_name)
    yield port.pedal, DeviceSession(transport)
    transport.close()
    port.close()


def test_real_ports_connect_read_write_and_verify(virtual):
    pedal, s = virtual
    info = s.connect()
    assert (info.fw_major, info.fw_minor, info.is_jr) == (1, 90, False)
    for t, n in ((1, 251), (2, 99), (3, 63), (4, 0), (5, 19), (6, 139)):
        frame = s.pull_record(t, n)
        assert frame.values == pedal.records[(t, n)].values
    frame = s.pull_record(1, 7)
    wrap(frame).name = "Edited"
    s.push_record(frame)
    assert s.read_back_compare(frame)
    assert pedal.rejected == 0


def test_real_ports_select_preset(virtual):
    pedal, s = virtual
    s.select_preset(200, 0)
    s.connect()  # answered in order, so the messages above have been handled by now
    assert pedal.received[:2] == [bytes([0xB0, 0, 1]), bytes([0xC0, 72])]
    assert pedal.current_preset == 200
