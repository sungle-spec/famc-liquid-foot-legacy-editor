"""DeviceSession tests against FakeTransport -- no hardware, no Qt needed (this is the
Qt-independent business-logic layer transfer_runner.py / app.py drive)."""
from __future__ import annotations

import pytest

from lflegacy.codec.frame import Frame
from lflegacy.comms import protocol as P
from lflegacy.comms.errors import FirmwareTooOld, NoReply
from lflegacy.model.config import MODEL_JR, MODEL_PRO
from lflegacy.ui.device_session import DeviceSession

from .fake_transport import FakeTransport

ZERO_TIMING = P.Timing(
    pre_send_delay=0, inter_record_delay=0, reply_timeout_short=0,
    reply_timeout_long=0, connection_timeout=0,
)


def _connection_reply(fw_major=1, fw_minor=90, is_jr=False) -> bytes:
    reply = bytearray(17)
    reply[4] = fw_major
    reply[5] = fw_minor
    reply[9] = MODEL_JR if is_jr else MODEL_PRO
    return bytes(reply)


def _echo_transport(record_type: int, wire_size_values: int) -> FakeTransport:
    """Replies to any request with a frame of `record_type` whose rec_num matches the
    requested n field."""

    def on_send(req: bytes):
        n = (req[7] << 12) | (req[8] << 8) | (req[9] << 4) | (req[10] & 0xF)
        return Frame.new(record_type, rec_num=n, values=[0] * wire_size_values).to_bytes()

    return FakeTransport(on_send=on_send)


def test_connect_sets_info_and_profile():
    transport = FakeTransport(on_send=lambda req: _connection_reply(1, 58, True))
    session = DeviceSession(transport, timing=ZERO_TIMING)
    info = session.connect()
    assert info.is_jr is True
    assert session.profile.name == "Junior"


def test_pull_record_roundtrip():
    transport = _echo_transport(1, 130)
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frame = session.pull_record(1, 7)
    assert frame.type == 1
    assert frame.rec_num == 7


def test_push_record_sends_frame_bytes():
    transport = FakeTransport()
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frame = Frame.new(5, rec_num=0, values=[0] * 37)
    session.push_record(frame)
    assert transport.sent == [frame.to_bytes()]


def test_read_back_compare_true_when_matching():
    transport = _echo_transport(1, 130)
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frame = Frame.new(1, rec_num=3, values=[0] * 130)
    assert session.read_back_compare(frame) is True


def test_read_back_compare_false_when_device_differs():
    def on_send(req):
        return Frame.new(1, rec_num=3, values=[1] * 130).to_bytes()

    transport = FakeTransport(on_send=on_send)
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frame = Frame.new(1, rec_num=3, values=[0] * 130)
    assert session.read_back_compare(frame) is False


def test_pull_type_collects_all_requested():
    transport = _echo_transport(5, 37)
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frames = session.pull_type(5, [0, 1, 2])
    assert [f.rec_num for f in frames] == [0, 1, 2]


def test_push_frames_sends_in_given_order():
    transport = FakeTransport()
    session = DeviceSession(transport, timing=ZERO_TIMING)
    frames = [Frame.new(5, rec_num=i, values=[0] * 37) for i in (2, 0, 1)]
    session.push_frames(frames)
    assert transport.sent == [f.to_bytes() for f in frames]


def test_pull_full_dump_requires_firmware_130():
    transport = FakeTransport(on_send=lambda req: _connection_reply(1, 20, False))  # fw 1.20
    session = DeviceSession(transport, timing=ZERO_TIMING)
    with pytest.raises(FirmwareTooOld):
        session.pull_full_dump()


def test_pull_full_dump_connects_automatically_if_needed():
    def on_send(req):
        op = req[5]
        if op == P.OP_CONNECTION_TEST:
            return _connection_reply(1, 90, False)
        # Reply with whatever type/rec_num matches the opcode's expected type.
        n = (req[7] << 12) | (req[8] << 8) | (req[9] << 4) | (req[10] & 0xF)
        rtype = P.REPLY_TYPE_FOR_OP[op]
        from lflegacy.codec.frame import TYPE_LAYOUT

        nv = (TYPE_LAYOUT[rtype].wire_sizes[0] - TYPE_LAYOUT[rtype].data_off - 5) // 2
        return Frame.new(rtype, rec_num=n, values=[0] * nv).to_bytes()

    transport = FakeTransport(on_send=on_send)
    session = DeviceSession(transport, timing=ZERO_TIMING)
    assert session.info is None
    dump = session.pull_full_dump()
    assert session.info is not None
    counts = dump.counts()
    assert counts[1] == 252  # Preset
    assert counts[2] == 100  # Song
    assert counts[4] == 1  # Config


def test_push_full_dump_orders_by_type_then_recnum():
    transport = FakeTransport()
    session = DeviceSession(transport, timing=ZERO_TIMING)
    from lflegacy.codec.dump import Dump

    frames = [
        Frame.new(4, rec_num=0, values=[0] * 255),  # Config
        Frame.new(2, rec_num=1, values=[0] * 76),  # Song
        Frame.new(1, rec_num=0, values=[0] * 130),  # Preset
        Frame.new(2, rec_num=0, values=[0] * 76),  # Song
    ]
    dump = Dump(frames=frames)
    session.push_full_dump(dump)
    sent_types_recnums = []
    for raw in transport.sent:
        f = Frame.parse(raw)
        sent_types_recnums.append((f.type, f.rec_num))
    # FULL_DUMP_TYPES order: Preset, Song, Setlist, IASwitch, SysexMsg, Config.
    assert sent_types_recnums == [(1, 0), (2, 0), (2, 1), (4, 0)]


def test_select_preset_delegates_to_protocol():
    transport = FakeTransport()
    session = DeviceSession(transport, timing=ZERO_TIMING)
    session.select_preset(10, midi_channel=0)
    assert len(transport.sent) == 2  # bank-select + program-change
