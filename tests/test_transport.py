"""MidiTransport tests against a fake mido backend (no real MIDI hardware/ports needed)."""
from __future__ import annotations

import sys
import types

import pytest


class _FakeMidoMessage:
    def __init__(self, type: str, data=None):
        self.type = type
        self.data = list(data or [])

    @classmethod
    def from_bytes(cls, data):
        return cls("sysex", data=list(data[1:-1]))


class _FakePort:
    def __init__(self):
        self.sent: list[_FakeMidoMessage] = []
        self._inbox: list[_FakeMidoMessage] = []
        self.closed = False

    def send(self, msg):
        self.sent.append(msg)

    def poll(self):
        return self._inbox.pop(0) if self._inbox else None

    def close(self):
        self.closed = True


@pytest.fixture
def fake_mido(monkeypatch):
    out_port = _FakePort()
    in_port = _FakePort()
    fake_mido = types.SimpleNamespace(
        Message=_FakeMidoMessage,
        open_output=lambda name: out_port,
        open_input=lambda name: in_port,
    )
    monkeypatch.setitem(sys.modules, "mido", fake_mido)
    return fake_mido, out_port, in_port


def test_midi_transport_send_strips_f0_f7_for_mido(fake_mido):
    from lflegacy.comms.transport import MidiTransport

    _, out_port, _ = fake_mido
    t = MidiTransport("OUT", "IN")
    t.send(bytes([0xF0, 0x01, 0x02, 0x03, 0xF7]))
    assert len(out_port.sent) == 1
    assert out_port.sent[0].type == "sysex"
    assert out_port.sent[0].data == [0x01, 0x02, 0x03]


def test_midi_transport_read_one_frame_wraps_f0_f7(fake_mido):
    from lflegacy.comms.transport import MidiTransport

    _, _, in_port = fake_mido
    in_port._inbox.append(_FakeMidoMessage("sysex", data=[0x00, 0x00, 0x7F, 0x00, 0x0F]))
    t = MidiTransport("OUT", "IN")
    frame = t.read_one_frame(overall_timeout=0.2)
    assert frame == bytes([0xF0, 0x00, 0x00, 0x7F, 0x00, 0x0F, 0xF7])


def test_midi_transport_read_one_frame_times_out_on_silence(fake_mido):
    from lflegacy.comms.transport import MidiTransport

    t = MidiTransport("OUT", "IN")
    frame = t.read_one_frame(overall_timeout=0.05)
    assert frame == b""


def test_midi_transport_flush_input_drains_queue(fake_mido):
    from lflegacy.comms.transport import MidiTransport

    _, _, in_port = fake_mido
    in_port._inbox.extend([_FakeMidoMessage("sysex", data=[1]), _FakeMidoMessage("sysex", data=[2])])
    t = MidiTransport("OUT", "IN")
    t.flush_input()
    assert in_port._inbox == []


def test_midi_transport_closes_output_if_input_open_fails(monkeypatch):
    from lflegacy.comms.transport import MidiTransport

    out_port = _FakePort()

    def boom(_name):
        raise OSError("no such input")

    fake_mido = types.SimpleNamespace(
        Message=_FakeMidoMessage,
        open_output=lambda name: out_port,
        open_input=boom,
    )
    monkeypatch.setitem(sys.modules, "mido", fake_mido)
    with pytest.raises(OSError, match="no such input"):
        MidiTransport("OUT", "IN")
    assert out_port.closed is True


def test_midi_transport_close_closes_both_ports(fake_mido):
    from lflegacy.comms.transport import MidiTransport

    _, out_port, in_port = fake_mido
    t = MidiTransport("OUT", "IN")
    t.close()
    assert out_port.closed is True
    assert in_port.closed is True


def test_split_sysex_finds_multiple_frames():
    from lflegacy.comms.transport import split_sysex

    data = bytes([0xF0, 1, 2, 0xF7]) + bytes([0xF0, 3, 0xF7])
    frames = split_sysex(data)
    assert frames == [bytes([0xF0, 1, 2, 0xF7]), bytes([0xF0, 3, 0xF7])]
