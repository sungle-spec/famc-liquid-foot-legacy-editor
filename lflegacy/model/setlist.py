"""Setlist record (type 5). Field order/offsets transcribed from Setlist.java
SetFromSysex (~L97-166) / SetToSysex (~L168-211). 37 values (sLength=37,
SETLIST_SYSEX_LENGTH=89). See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from .base import Record, read_ascii, write_ascii

SETLIST_COUNT = 20
SONG_SLOT_COUNT = 20
NAME_LEN = 16

NAME_OFF = 0
CONFIG_OFF = NAME_LEN  # 16, 1 value -- no getter/setter in the JAR; preserved verbatim
SONG_SLOTS_OFF = CONFIG_OFF + 1  # 17, 20 values, each a 0-based song number 0-99


class Setlist(Record):
    TYPE = 5

    @property
    def name(self) -> str:
        return read_ascii(self.values, NAME_OFF, NAME_LEN)

    @name.setter
    def name(self, text: str) -> None:
        write_ascii(self.values, NAME_OFF, NAME_LEN, text)

    def song_slot(self, n: int) -> int:
        return self.values[SONG_SLOTS_OFF + n]

    def set_song_slot(self, n: int, song_num: int) -> None:
        if 0 <= song_num < 100:
            self.values[SONG_SLOTS_OFF + n] = song_num
