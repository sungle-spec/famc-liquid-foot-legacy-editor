"""
Legacy Liquid Foot Pro/Junior sysex protocol: requests, connection test, and paced
send/receive. Modeled directly on MidiFootController.java (`SendMsg`,
`GetFootControllerConnected`, and the polling `Get*`/`Load*` methods). There is no
acknowledgement protocol for writes -- see `send_record`. See docs/LEGACY_PROTOCOL.md.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from ..codec.frame import (
    SYSEX_END,
    SYSEX_START,
    TYPE_LAYOUT,
    Frame,
    FrameError,
    RecNum,
    int_to_nibbles,
)
from .errors import Cancelled, FirmwareTooOld, NoReply
from .transport import Transport

# Request opcodes (frame byte 5 in a request; byte 6 (sub) is 0x02, vs 0x01 in a dump).
# MidiFootController.java SendMsg (~L776-845).
OP_GET_SYSEXMSG = 9
OP_GET_PRESET = 10
OP_GET_SONG = 11
OP_GET_IASWITCH = 12
OP_GET_SETLIST = 13
OP_GET_CONFIG = 14
OP_CONNECTION_TEST = 15

# opcode -> expected reply record type (the dump TYPE byte, frame byte 5 with sub=0x01).
REPLY_TYPE_FOR_OP: dict[int, int] = {
    OP_GET_SYSEXMSG: 6,
    OP_GET_PRESET: 1,
    OP_GET_SONG: 2,
    OP_GET_IASWITCH: 3,
    OP_GET_SETLIST: 5,
    OP_GET_CONFIG: 4,
}
OP_FOR_TYPE: dict[int, int] = {v: k for k, v in REPLY_TYPE_FOR_OP.items()}

MIN_FIRMWARE_FOR_PARTIAL = 130  # MidiFootController.java NEEDED_FIRMWARE_MIN


@dataclass
class Timing:
    """All protocol timing lives here so tests can zero it and the UI can expose exactly
    one user-facing knob (`inter_record_delay`, matching GlobalConfig.Delay_Save_Pause)."""

    pre_send_delay: float = 0.02  # MidiFootController.SendMsg(byte[]) ~L761-774
    inter_record_delay: float = 0.10  # GlobalConfig.Delay_Save_Pause default (range 0-0.2s)
    reply_timeout_short: float = 0.4  # Config/Song/SysexMsg get (~40 x 10ms poll attempts)
    reply_timeout_long: float = 0.7  # Preset/IASwitch get (~70 x 10ms poll attempts)
    connection_timeout: float = 1.1  # connection test (~110 x 10ms poll attempts)


@dataclass(frozen=True)
class DeviceInfo:
    fw_major: int
    fw_minor: int
    is_jr: bool
    has_base_module: bool = False
    has_lite_extender: bool = False
    has_feature_set_a: bool = False

    @property
    def firmware_version(self) -> int:
        """Config.java GetVersionNum(): verMajor*100 + verMinor."""
        return self.fw_major * 100 + self.fw_minor

    @property
    def supports_partial_dumps(self) -> bool:
        return self.firmware_version >= MIN_FIRMWARE_FOR_PARTIAL


ProgressCB = Callable[[int, int, int], None]  # (done, total, rec_num) -> None


def build_request(op: int, n: int, dev_id: int = 0x7F) -> bytes:
    """F0 00 00 <id> 00 <op> 02 <n:4 nibbles> F7. MidiFootController.java SendMsg (~L825-845)."""
    header = bytes([SYSEX_START, 0x00, 0x00, dev_id & 0x7F, 0x00, op & 0xFF, 0x02])
    return header + int_to_nibbles(n, 4) + bytes([SYSEX_END])


def parse_connection_reply(raw: bytes) -> DeviceInfo:
    """17-byte connection-test reply. Config.java SetHardwareConfigSysex (~L322-343):
    [4]=verMajor, [5]=verMinor, [6]=base module, [7]=lite extender, [8]=feature set A,
    [9]=model flag (0=Pro, 5=Jr)."""
    if len(raw) != 17:
        raise NoReply(f"connection-test reply must be 17 bytes, got {len(raw)}")
    return DeviceInfo(
        fw_major=raw[4], fw_minor=raw[5], is_jr=(raw[9] == 5),
        has_base_module=(raw[6] == 1), has_lite_extender=(raw[7] == 1),
        has_feature_set_a=(raw[8] == 1),
    )


def _ask(transport: Transport, request: bytes, timeout: float, timing: Timing) -> bytes:
    """Send a request and return the first message that isn't our own request coming back
    (which happens with MIDI Thru on, or an interface that loops). b"" on silence."""
    transport.flush_input()
    time.sleep(timing.pre_send_delay)
    transport.send(request)
    deadline = time.monotonic() + timeout
    while True:
        raw = transport.read_one_frame(overall_timeout=max(0.0, deadline - time.monotonic()))
        if raw != request:
            return raw


def connection_test(
    transport: Transport, *, dev_id: int = 0x7F, timing: Timing | None = None
) -> DeviceInfo:
    """MidiFootController.java GetFootControllerConnected (~L112-135)."""
    timing = timing or Timing()
    raw = _ask(transport, build_request(OP_CONNECTION_TEST, 0, dev_id), timing.connection_timeout, timing)
    if not raw:
        raise NoReply("no reply to connection test")
    return parse_connection_reply(raw)


def select_preset(
    transport: Transport, preset_num: int, midi_channel: int, *, timing: Timing | None = None
) -> None:
    """Not sysex: a Bank-Select (CC#0) followed by a Program Change, matching
    MidiFootController.java's CMD_CHANGE_PRESET branch (~L796-805).

    `preset_num` is 0-based (0-251), matching Preset.rec_num throughout this codebase.
    `midi_channel` is 0-based (0-15), matching Config.midi_receive_channel.
    """
    if not 0 <= preset_num <= 251:
        raise ValueError("preset_num must be 0-251")
    timing = timing or Timing()
    bank, pc = divmod(preset_num, 128)
    chan = midi_channel & 0xF
    time.sleep(timing.pre_send_delay)
    transport.send(bytes([0xB0 | chan, 0x00, bank & 0x7F]))
    time.sleep(timing.pre_send_delay)
    transport.send(bytes([0xC0 | chan, pc & 0x7F]))


def pull_record(
    transport: Transport,
    op: int,
    rec_num: int,
    *,
    dev_id: int = 0x7F,
    timing: Timing | None = None,
    retries: int = 1,
) -> Frame:
    """Request one record and wait for its reply, trying up to `retries` more times if it is
    missing, damaged, or not the record asked for. (The original checks none of that.)

    A reply whose checksum is wrong is asked for again, and accepted only if the very same bytes
    come back twice: noise on the line doesn't repeat, whereas a unit that simply computes its
    checksum differently would. The caller can still see `frame.checksum_ok`."""
    timing = timing or Timing()
    is_long = op in (OP_GET_PRESET, OP_GET_IASWITCH)
    overall = timing.reply_timeout_long if is_long else timing.reply_timeout_short
    expected_type = REPLY_TYPE_FOR_OP[op]

    last_error: Exception = NoReply("pull_record: no attempts made")
    damaged = b""
    for _ in range(retries + 1):
        raw = _ask(transport, build_request(op, rec_num, dev_id), overall, timing)
        if not raw:
            last_error = NoReply(f"no reply requesting type {expected_type} rec {rec_num}")
            continue
        try:
            frame = Frame.parse(raw, strict=False)
        except FrameError as e:
            last_error = e
            continue
        if frame.type != expected_type:
            last_error = NoReply(
                f"expected reply type {expected_type}, got {frame.type} for rec {rec_num}"
            )
            continue
        if TYPE_LAYOUT[expected_type].recnum is not RecNum.NONE and frame.rec_num != rec_num:
            last_error = NoReply(f"asked for record {rec_num + 1} but was sent {frame.rec_num + 1}")
            continue
        if not frame.checksum_ok and raw != damaged:
            damaged = raw
            last_error = NoReply(f"record {rec_num + 1} arrived damaged (checksum mismatch)")
            continue
        return frame
    raise last_error


def pull_records(
    transport: Transport,
    op: int,
    rec_nums: list[int],
    *,
    dev_id: int = 0x7F,
    timing: Timing | None = None,
    progress_cb: ProgressCB | None = None,
    cancel_event=None,
    max_consecutive_misses: int = 3,
    missing: list[int] | None = None,
) -> list[Frame]:
    """Pull a range of records of one type, in order. A record that can't be read after a retry
    is skipped and its number appended to `missing`. Raises NoReply once
    `max_consecutive_misses` fail in a row (the unit has stopped answering) and Cancelled if
    `cancel_event` is set, so a caller can't mistake part of a rig for all of it."""
    timing = timing or Timing()
    out: list[Frame] = []
    misses = 0
    total = len(rec_nums)
    for i, rec_num in enumerate(rec_nums):
        if cancel_event is not None and cancel_event.is_set():
            raise Cancelled(f"cancelled after {len(out)} of {total} records")
        try:
            out.append(pull_record(transport, op, rec_num, dev_id=dev_id, timing=timing))
            misses = 0
        except (NoReply, FrameError) as e:
            misses += 1
            if missing is not None:
                missing.append(rec_num)
            if misses >= max_consecutive_misses:
                raise NoReply(f"the Liquid-Foot stopped answering ({e})") from e
        if progress_cb is not None:
            progress_cb(i + 1, total, rec_num)
    return out


def send_record(transport: Transport, frame: Frame, *, timing: Timing | None = None) -> None:
    """Fire-and-forget write -- the protocol has no acknowledgement (MidiFootController.java
    SendMsg(byte[]), ~L761-774: a pre-send sleep, then send, nothing more). Callers that want
    any confirmation must pull_record the same (type, rec_num) back and compare."""
    timing = timing or Timing()
    time.sleep(timing.pre_send_delay)
    transport.send(frame.to_bytes())


def send_records(
    transport: Transport,
    frames: list[Frame],
    *,
    timing: Timing | None = None,
    progress_cb: ProgressCB | None = None,
    cancel_event=None,
) -> None:
    """Bulk write, paced with `timing.inter_record_delay` between records (GlobalConfig's
    configurable save-pause). No acknowledgement; see `send_record`."""
    timing = timing or Timing()
    total = len(frames)
    for i, frame in enumerate(frames):
        if cancel_event is not None and cancel_event.is_set():
            raise Cancelled(f"cancelled after sending {i} of {total} records")
        send_record(transport, frame, timing=timing)
        if i < total - 1:
            time.sleep(timing.inter_record_delay)
        if progress_cb is not None:
            progress_cb(i + 1, total, frame.rec_num)


def require_partial_dump_support(info: DeviceInfo) -> None:
    if not info.supports_partial_dumps:
        raise FirmwareTooOld(
            f"firmware {info.fw_major}.{info.fw_minor} does not support partial dumps "
            f"(requires >= 1.30)"
        )
