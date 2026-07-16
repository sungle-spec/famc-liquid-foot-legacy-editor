"""
Low-level FAMC Liquid Foot Pro/Junior legacy sysex frame codec.

A device backup (.syx) is a concatenation of frames, each one MIDI System Exclusive message:

    F0 00 00 <ID> 00 <TYPE> <SUB> <NUM...> <LEN:2 nibbles> <nibble data>
        <CHECKSUM:4 nibbles> F7

Payload values are nibble-encoded (one logical byte -> two wire bytes: high nibble, low
nibble), the same scheme the descendant Liquid Foot+ format uses -- but this legacy format
also carries a trailing 4-nibble additive checksum before F7, which Liquid Foot+ later
dropped. Record-number width and presence vary per record type. See
docs/LEGACY_PROTOCOL.md for the full extraction (byte-exact verified against a real device
backup) and JAR source references.

This module is pure and IO-free: bytes <-> Frame. Editing `values` and calling `to_bytes()`
reproduces the original bytes for an unedited frame, because decode -> re-encode is the
identity transform (nibble round-trip + checksum recompute over unchanged payload).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

SYSEX_START = 0xF0
SYSEX_END = 0xF7
DUMP_SUB = 0x01
REQUEST_SUB = 0x02

TYPE_NAMES = {
    1: "Preset",
    2: "Song",
    3: "IASwitch",
    4: "Config",
    5: "Setlist",
    6: "SysexMsg",
}


class RecNum(Enum):
    """How a record's number is encoded in the header. See docs/LEGACY_PROTOCOL.md."""

    NONE = "none"  # no record-number field at all (Config: exactly one record)
    RAW1 = "raw1"  # one raw byte, full 0-255 value (not nibble-split)
    NIB2 = "nib2"  # 2 nibble-bytes -> 0-255 value (hi<<4 | lo)
    NIB4 = "nib4"  # 4 nibble-bytes -> 0-65535 value


@dataclass(frozen=True)
class Layout:
    """Per-record-type header shape, extracted from MidiFootController.java /
    <Type>.java `SetFromSysex`/`SetToSysex` (see docs/LEGACY_PROTOCOL.md for line refs)."""

    recnum: RecNum
    recnum_off: int  # offset of the first record-number byte; -1 if RecNum.NONE
    len_off: int  # offset of the 2-nibble payload-length field
    data_off: int  # offset of the first payload nibble byte
    wire_sizes: tuple[int, ...]  # accepted total F0..F7 message lengths
    count: int  # number of records of this type (same for Pro and Junior)


# type byte (frame[5]) -> Layout
TYPE_LAYOUT: dict[int, Layout] = {
    1: Layout(RecNum.NIB4, 7, 11, 13, (278,), 252),  # Preset
    2: Layout(RecNum.RAW1, 7, 8, 10, (167, 99), 100),  # Song (+ legacy 99-byte variant)
    3: Layout(RecNum.RAW1, 7, 8, 10, (277,), 64),  # IASwitch
    4: Layout(RecNum.NONE, -1, 7, 9, (524,), 1),  # Config
    5: Layout(RecNum.RAW1, 7, 8, 10, (89,), 20),  # Setlist
    6: Layout(RecNum.NIB2, 7, 9, 11, (84,), 140),  # SysexMsg
}

# The wire-size -> type mapping is unambiguous (no two types share a size); used by dump.py
# for the original loader's length-based classification.
_SIZE_TO_TYPE: dict[int, int] = {}
for _t, _layout in TYPE_LAYOUT.items():
    for _size in _layout.wire_sizes:
        _SIZE_TO_TYPE[_size] = _t


class FrameError(ValueError):
    """A frame failed to parse (bad framing, unknown type, or size mismatch)."""


class ChecksumError(FrameError):
    """A frame parsed structurally but its trailing checksum didn't match its payload."""


def nibbles_to_values(region: bytes) -> list[int]:
    """Decode a nibble-encoded byte region into logical byte values."""
    return [(region[k] << 4) | (region[k + 1] & 0xF) for k in range(0, len(region) - 1, 2)]


def values_to_nibbles(values: list[int]) -> bytearray:
    """Encode logical byte values into a nibble-encoded byte region."""
    out = bytearray()
    for v in values:
        out.append((v >> 4) & 0xF)
        out.append(v & 0xF)
    return out


def nibbles_to_int(region: bytes) -> int:
    """Decode a run of nibble-bytes (any width) into one big-endian integer."""
    v = 0
    for b in region:
        v = (v << 4) | (b & 0xF)
    return v


def int_to_nibbles(value: int, width: int) -> bytes:
    """Encode an integer into `width` big-endian nibble-bytes."""
    return bytes((value >> (4 * (width - 1 - i))) & 0xF for i in range(width))


def checksum4(nibble_payload: bytes) -> bytes:
    """Additive checksum over every payload nibble byte, as 4 big-endian nibbles."""
    total = sum(nibble_payload) & 0xFFFF
    return int_to_nibbles(total, 4)


def _read_recnum(frame: bytes, layout: Layout) -> int:
    if layout.recnum is RecNum.NONE:
        return 0
    off = layout.recnum_off
    if layout.recnum is RecNum.RAW1:
        return frame[off] & 0xFF
    if layout.recnum is RecNum.NIB2:
        return nibbles_to_int(frame[off: off + 2])
    if layout.recnum is RecNum.NIB4:
        return nibbles_to_int(frame[off: off + 4])
    raise AssertionError(layout.recnum)


def _write_recnum(rec_num: int, layout: Layout) -> bytes:
    if layout.recnum is RecNum.NONE:
        return b""
    if layout.recnum is RecNum.RAW1:
        return bytes([rec_num & 0xFF])
    if layout.recnum is RecNum.NIB2:
        return int_to_nibbles(rec_num, 2)
    if layout.recnum is RecNum.NIB4:
        return int_to_nibbles(rec_num, 4)
    raise AssertionError(layout.recnum)


def _build_header(
    type_: int, sub: int, rec_num: int, dev_id: int, layout: Layout, nvalues: int
) -> bytearray:
    header = bytearray(layout.data_off)
    header[0] = SYSEX_START
    header[3] = dev_id & 0x7F
    header[5] = type_
    header[6] = sub
    rn = _write_recnum(rec_num, layout)
    if rn:
        header[layout.recnum_off: layout.recnum_off + len(rn)] = rn
    header[layout.len_off: layout.len_off + 2] = int_to_nibbles(nvalues, 2)
    return header


@dataclass
class Frame:
    """One decoded legacy sysex record.

    `values` is the decoded payload (one int per logical byte). `raw`, when present, keeps
    the exact original bytes so the header (device ID, sub-byte, record number) round-trips
    even for fields this codec doesn't specifically model. Edits go through `values`;
    `to_bytes()` rebuilds the header from `raw` (or synthesizes one for a fresh frame) and
    re-nibbles `values`, recomputing the checksum.
    """

    type: int
    sub: int
    rec_num: int
    dev_id: int
    values: list[int]
    variant: str = ""  # "" normal, "song99" for the legacy short Song record
    checksum_ok: bool = True
    raw: bytes = field(repr=False, default=b"")

    @property
    def name(self) -> str:
        return TYPE_NAMES.get(self.type, f"type{self.type}")

    @classmethod
    def new(cls, type_: int, rec_num: int, values: list[int], *, dev_id: int = 0x7F) -> "Frame":
        """Build a fresh record (e.g. a blank/default one) not derived from any wire bytes."""
        return cls(type=type_, sub=DUMP_SUB, rec_num=rec_num, dev_id=dev_id, values=list(values))

    @classmethod
    def parse(cls, frame: bytes, *, strict: bool = True) -> "Frame":
        if len(frame) < 14 or frame[0] != SYSEX_START or frame[-1] != SYSEX_END:
            raise FrameError("not a sysex frame")
        t = frame[5]
        if t not in TYPE_LAYOUT:
            raise FrameError(f"unknown record type {t}")
        layout = TYPE_LAYOUT[t]
        if len(frame) not in layout.wire_sizes:
            raise FrameError(
                f"type {t} ({TYPE_NAMES.get(t)}): unexpected size {len(frame)}, "
                f"expected one of {layout.wire_sizes}"
            )
        nv = (frame[layout.len_off] << 4) | (frame[layout.len_off + 1] & 0xF)
        payload_end = layout.data_off + 2 * nv
        expected_len = payload_end + 4 + 1
        if expected_len != len(frame):
            raise FrameError(
                f"type {t}: length field {nv} implies {expected_len} bytes, got {len(frame)}"
            )
        variant = "song99" if (t == 2 and len(frame) == 99) else ""
        rec_num = _read_recnum(frame, layout)
        payload_region = frame[layout.data_off: payload_end]
        values = nibbles_to_values(payload_region)
        stored_checksum = frame[payload_end: payload_end + 4]
        checksum_ok = bytes(stored_checksum) == checksum4(bytes(payload_region))
        if strict and not checksum_ok:
            raise ChecksumError(f"type {t} rec {rec_num}: checksum mismatch")
        return cls(
            type=t,
            sub=frame[6],
            rec_num=rec_num,
            dev_id=frame[3],
            values=values,
            variant=variant,
            checksum_ok=checksum_ok,
            raw=bytes(frame),
        )

    def to_bytes(self) -> bytes:
        """Re-encode this frame. The header is always synthesized from this Frame's own
        fields (type/sub/rec_num/dev_id/payload length) rather than copied from `raw` --
        every header byte for every known type is accounted for by those fields (verified
        against real device headers), so this is byte-exact for an unedited frame *and*
        correctly reflects mutations like `frame.rec_num = ...` (used by preset reordering).
        Payload and checksum are always recomputed from `values`."""
        layout = TYPE_LAYOUT[self.type]
        header = _build_header(self.type, self.sub, self.rec_num, self.dev_id, layout, len(self.values))
        body = bytes(values_to_nibbles(self.values))
        checksum = checksum4(body)
        return bytes(header) + body + checksum + bytes([SYSEX_END])


def split_frames(data: bytes) -> list[bytes]:
    """Split a byte stream into raw F0..F7 frames (inclusive)."""
    frames: list[bytes] = []
    i, n = 0, len(data)
    while i < n:
        if data[i] != SYSEX_START:
            i += 1
            continue
        j = data.find(SYSEX_END, i + 1)
        if j == -1:
            break
        frames.append(data[i: j + 1])
        i = j + 1
    return frames
