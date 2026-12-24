"""Blank records, value-for-value what the original editor's Clear*() methods produce (checked
by tests/test_oracle.py). Unused MIDI cells use the canonical 70 00 00 encoding throughout;
ClearPreset() itself leaves a few harmless stray 70s in data bytes."""
from __future__ import annotations

from ..codec.frame import TYPE_LAYOUT, Frame

_EMPTY_CELL = [0x70, 0, 0]


def _text(s: str) -> list[int]:
    return list(s.ljust(16).encode("ascii"))


_BLANK: dict[int, list[int]] = {
    # name, 64 button states, 4 pedals (cmd/cc), min, max, config (tempo 100), MIDI, overrides
    1: _text("NO PRESET") + [0] * 16 + [0x70, 0] * 4 + [0] * 4 + [127] * 4 + [0, 100, 0, 0]
    + _EMPTY_CELL * 16 + [0] * 30,
    2: _text("NO SONG") + [0] * 26 + _EMPTY_CELL * 5 + [0] * 19,
    3: [0] * 131,
    5: _text("NO SETLIST NAME") + [0] * 21,
    6: [0] * 16 + _text("") + [0, 0],
}

# No blank Config on purpose: it carries expression-pedal calibration and device identity, so
# writing an invented one to a real unit could wipe its calibration. Pull it from the device.
BLANKABLE_TYPES = tuple(_BLANK)


def blank_values(type_: int) -> list[int]:
    return list(_BLANK[type_])


def add_missing(dump, types: tuple[int, ...]) -> int:
    """Append a blank record for every absent slot of `types`; returns how many were added."""
    added = 0
    for t in types:
        have = {f.rec_num for f in dump.by_type(t)}
        for n in range(TYPE_LAYOUT[t].count):
            if n not in have:
                dump.frames.append(Frame.new(t, n, blank_values(t)))
                added += 1
    return added
