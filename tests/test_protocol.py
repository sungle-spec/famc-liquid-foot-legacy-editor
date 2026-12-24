"""Protocol tests: golden request bytes, connection test, pull/send pacing and retry, all
against FakeTransport -- no hardware needed."""
from __future__ import annotations

import pytest

from lflegacy.codec.frame import Frame, int_to_nibbles
from lflegacy.comms.errors import Cancelled, FirmwareTooOld, NoReply
from lflegacy.comms import protocol as P

from .fake_transport import FakeTransport

ZERO_TIMING = P.Timing(
    pre_send_delay=0,
    inter_record_delay=0,
    reply_timeout_short=0,
    reply_timeout_long=0,
    connection_timeout=0,
)


# --- golden request bytes -----------------------------------------------------------------


@pytest.mark.parametrize(
    "op,n",
    [
        (P.OP_GET_SYSEXMSG, 0),
        (P.OP_GET_PRESET, 0),
        (P.OP_GET_SONG, 5),
        (P.OP_GET_IASWITCH, 63),
        (P.OP_GET_SETLIST, 19),
        (P.OP_GET_CONFIG, 0),
        (P.OP_CONNECTION_TEST, 0),
    ],
)
def test_build_request_golden_bytes(op, n):
    raw = P.build_request(op, n)
    expected = bytes([0xF0, 0x00, 0x00, 0x7F, 0x00, op, 0x02]) + int_to_nibbles(n, 4) + bytes([0xF7])
    assert raw == expected
    assert len(raw) == 12


def test_build_request_uses_given_device_id():
    raw = P.build_request(P.OP_GET_PRESET, 0, dev_id=0x10)
    assert raw[3] == 0x10


def test_build_request_4nibble_n_field_full_range():
    raw = P.build_request(P.OP_GET_PRESET, 0xBEEF & 0xFFFF)
    # n=0xBEEF as 4 nibbles
    assert raw[7:11] == bytes([0xB, 0xE, 0xE, 0xF])


# --- connection test ------------------------------------------------------------------------


def _connection_reply(fw_major, fw_minor, is_jr) -> bytes:
    reply = bytearray(17)
    reply[4] = fw_major
    reply[5] = fw_minor
    reply[9] = 5 if is_jr else 0
    return bytes(reply)


def test_connection_test_parses_pro_reply():
    transport = FakeTransport(on_send=lambda req: _connection_reply(1, 90, False))
    info = P.connection_test(transport, timing=ZERO_TIMING)
    assert info.fw_major == 1
    assert info.fw_minor == 90
    assert info.is_jr is False
    assert info.firmware_version == 190
    assert info.supports_partial_dumps is True


def test_connection_test_parses_jr_reply():
    transport = FakeTransport(on_send=lambda req: _connection_reply(1, 58, True))
    info = P.connection_test(transport, timing=ZERO_TIMING)
    assert info.is_jr is True
    assert info.firmware_version == 158


def test_connection_test_no_reply_raises():
    transport = FakeTransport(on_send=lambda req: None)
    with pytest.raises(NoReply):
        P.connection_test(transport, timing=ZERO_TIMING)


def test_connection_test_garbage_length_raises():
    transport = FakeTransport(on_send=lambda req: b"\x00" * 5)
    with pytest.raises(NoReply):
        P.connection_test(transport, timing=ZERO_TIMING)


@pytest.mark.parametrize(
    "major,minor,expected",
    [(1, 30, True), (1, 29, False), (1, 90, True), (0, 99, False)],
)
def test_firmware_gate(major, minor, expected):
    info = P.DeviceInfo(fw_major=major, fw_minor=minor, is_jr=False)
    assert info.supports_partial_dumps is expected
    if expected:
        P.require_partial_dump_support(info)
    else:
        with pytest.raises(FirmwareTooOld):
            P.require_partial_dump_support(info)


# --- pull_record / pull_records -------------------------------------------------------------


def _preset_reply(rec_num: int) -> bytes:
    f = Frame.new(1, rec_num=rec_num, values=[0] * 130)
    return f.to_bytes()


def test_pull_record_happy_path():
    transport = FakeTransport(on_send=lambda req: _preset_reply(3))
    frame = P.pull_record(transport, P.OP_GET_PRESET, 3, timing=ZERO_TIMING)
    assert frame.type == 1
    assert frame.rec_num == 3


def test_pull_record_retries_then_succeeds():
    calls = {"n": 0}

    def on_send(req):
        calls["n"] += 1
        if calls["n"] == 1:
            return None  # first attempt: silence
        return _preset_reply(0)

    transport = FakeTransport(on_send=on_send)
    frame = P.pull_record(transport, P.OP_GET_PRESET, 0, timing=ZERO_TIMING, retries=1)
    assert frame.rec_num == 0
    assert calls["n"] == 2


def test_pull_record_exhausted_retries_raises():
    transport = FakeTransport(on_send=lambda req: None)
    with pytest.raises(NoReply):
        P.pull_record(transport, P.OP_GET_PRESET, 0, timing=ZERO_TIMING, retries=2)


def test_pull_record_wrong_reply_type_is_treated_as_failure():
    # Device answers with a Song frame when we asked for a Preset.
    wrong = Frame.new(2, rec_num=0, values=[0] * 76).to_bytes()
    transport = FakeTransport(on_send=lambda req: wrong)
    with pytest.raises(NoReply):
        P.pull_record(transport, P.OP_GET_PRESET, 0, timing=ZERO_TIMING, retries=0)


def test_pull_records_collects_all():
    # Reply with whatever rec_num was requested, decoded from the request frame itself.
    def on_send(req):
        n = (req[7] << 12) | (req[8] << 8) | (req[9] << 4) | (req[10] & 0xF)
        return _preset_reply(n)

    transport = FakeTransport(on_send=on_send)
    frames = P.pull_records(transport, P.OP_GET_PRESET, [0, 1, 2], timing=ZERO_TIMING)
    assert [f.rec_num for f in frames] == [0, 1, 2]


def test_pull_records_gives_up_after_consecutive_misses():
    transport = FakeTransport(on_send=lambda req: None)
    with pytest.raises(NoReply, match="stopped answering"):
        P.pull_records(
            transport, P.OP_GET_PRESET, list(range(100)), timing=ZERO_TIMING,
            max_consecutive_misses=5,
        )
    assert len(transport.sent) == 10  # 5 records, each tried twice; not all 100


def test_pull_records_progress_callback_and_cancel():
    import threading

    def on_send(req):
        n = (req[7] << 12) | (req[8] << 8) | (req[9] << 4) | (req[10] & 0xF)
        return _preset_reply(n)

    transport = FakeTransport(on_send=on_send)
    cancel = threading.Event()
    seen = []

    def progress(done, total, rec_num):
        seen.append((done, total, rec_num))
        if done == 2:
            cancel.set()

    with pytest.raises(Cancelled):
        P.pull_records(
            transport, P.OP_GET_PRESET, [0, 1, 2, 3, 4], timing=ZERO_TIMING,
            progress_cb=progress, cancel_event=cancel,
        )
    assert len(transport.sent) == 2
    assert seen[-1][0] == 2


# --- send_record / send_records --------------------------------------------------------------


def test_send_record_sends_frame_bytes_exactly():
    transport = FakeTransport()
    frame = Frame.new(5, rec_num=0, values=[0] * 37)
    P.send_record(transport, frame, timing=ZERO_TIMING)
    assert transport.sent == [frame.to_bytes()]


def test_send_records_paces_between_but_not_after_last(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(P.time, "sleep", lambda s: sleeps.append(s))

    timing = P.Timing(pre_send_delay=0.02, inter_record_delay=0.1)
    transport = FakeTransport()
    frames = [Frame.new(5, rec_num=i, values=[0] * 37) for i in range(3)]
    P.send_records(transport, frames, timing=timing)

    assert len(transport.sent) == 3
    # 3 pre-send sleeps (0.02 each) + 2 inter-record sleeps (0.1 each, not after the last).
    assert sleeps.count(0.02) == 3
    assert sleeps.count(0.1) == 2


def test_send_records_respects_cancel_event():
    import threading

    transport = FakeTransport()
    frames = [Frame.new(5, rec_num=i, values=[0] * 37) for i in range(5)]
    cancel = threading.Event()

    def progress(done, total, rec_num):
        if done == 2:
            cancel.set()

    with pytest.raises(Cancelled):
        P.send_records(transport, frames, timing=ZERO_TIMING, progress_cb=progress, cancel_event=cancel)
    assert len(transport.sent) == 2


# --- select_preset ---------------------------------------------------------------------------


def test_select_preset_sends_bank_select_then_program_change():
    transport = FakeTransport()
    P.select_preset(transport, preset_num=140, midi_channel=2, timing=ZERO_TIMING)
    assert len(transport.sent) == 2
    bank_msg, pc_msg = transport.sent
    # preset 140 -> bank = 140 // 128 = 1, pc = 140 % 128 = 12
    assert bank_msg == bytes([0xB0 | 2, 0x00, 1])
    assert pc_msg == bytes([0xC0 | 2, 12])


def test_select_preset_rejects_out_of_range():
    transport = FakeTransport()
    with pytest.raises(ValueError):
        P.select_preset(transport, preset_num=252, midi_channel=0, timing=ZERO_TIMING)
