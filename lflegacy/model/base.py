"""Shared helpers for typed views over a codec Frame. See docs/LEGACY_PROTOCOL.md.

Every `<Type>.java SetName()`/`GetName()` pair in the original editor pads with spaces to a
fixed width and replaces any byte outside the printable ASCII range (0x20-0x7E) with a space
on write; `read_ascii`/`write_ascii` reproduce that exactly.
"""
from __future__ import annotations

from ..codec.frame import Frame

PRINTABLE_LO = 0x20
PRINTABLE_HI = 0x7E


def read_ascii(values: list[int], offset: int, length: int) -> str:
    return bytes(v & 0xFF for v in values[offset: offset + length]).decode("ascii", errors="replace")


def write_ascii(values: list[int], offset: int, length: int, text: str) -> None:
    padded = (text + " " * length)[:length]
    for i, ch in enumerate(padded):
        code = ord(ch)
        if code < PRINTABLE_LO or code > PRINTABLE_HI:
            code = PRINTABLE_LO
        values[offset + i] = code


def read_int_be(values: list[int], offset: int, width: int) -> int:
    """Read `width` logical bytes (each already 0-255) as one big-endian integer -- used
    for fields like Song.songPresets that pack a 16-bit value into two decoded bytes."""
    v = 0
    for i in range(width):
        v = (v << 8) | (values[offset + i] & 0xFF)
    return v


def write_int_be(values: list[int], offset: int, width: int, value: int) -> None:
    for i in range(width - 1, -1, -1):
        values[offset + i] = value & 0xFF
        value >>= 8


class Record:
    """Base class for typed views over a Frame's `values`. Subclasses set TYPE and expose
    named properties that read/write directly into `frame.values` -- edits are immediately
    reflected in `frame.to_bytes()`."""

    TYPE: int = 0

    def __init__(self, frame: Frame):
        if frame.type != self.TYPE:
            raise ValueError(f"expected frame type {self.TYPE}, got {frame.type}")
        self.frame = frame

    @property
    def values(self) -> list[int]:
        return self.frame.values

    @property
    def rec_num(self) -> int:
        return self.frame.rec_num

    def to_frame(self) -> Frame:
        return self.frame
