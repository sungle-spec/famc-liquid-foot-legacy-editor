"""Song record (type 2). Field order/offsets transcribed from Song.java SetFromSysex
(~L258-349) / SetToSysex (~L351-417). 76 values (167-byte wire form), or 42 values (legacy
99-byte form, `frame.variant == "song99"`) which omits midiOn/songtemp/config2. See
docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from .base import Record, read_ascii, read_int_be, write_ascii, write_int_be
from .midi import MidiCell, midi_cells

SONG_COUNT = 100
NAME_LEN = 16

NAME_OFF = 0
CONFIG_OFF = NAME_LEN  # 16, 2 values: [0]=tempo, [1]=flags bitfield
SONG_PRESETS_OFF = CONFIG_OFF + 2  # 18, 24 values (12 preset slots x 2 bytes big-endian)
# Only present in the 167-byte wire form (frame.variant != "song99"):
MIDI_ON_OFF = SONG_PRESETS_OFF + 24  # 42, 15 values (5 msgs x 3)
SONGTEMP_OFF = MIDI_ON_OFF + 15  # 57, 15 values (undocumented scratch; preserved verbatim)
CONFIG2_OFF = SONGTEMP_OFF + 15  # 72, 4 values

PRESET_SLOT_COUNT = 12
TRIGGER_MSG_COUNT = 5

# Song.java config[1] bit layout.
_PRESET_MODE_BIT = 0x01
_TEMPO_MODE_BIT = 0x02
_PBLOCK_BIT_BASE = 2  # bits 2-6 -> GetPBlock(n) for n in 2..6


class Song(Record):
    TYPE = 2

    @property
    def name(self) -> str:
        return read_ascii(self.values, NAME_OFF, NAME_LEN)

    @name.setter
    def name(self, text: str) -> None:
        write_ascii(self.values, NAME_OFF, NAME_LEN, text)

    @property
    def tempo(self) -> int:
        t = self.values[CONFIG_OFF]
        return t if 30 < t <= 250 else 100  # Song.java GetTempo() clamps to 100 (~L176-181)

    @tempo.setter
    def tempo(self, bpm: int) -> None:
        if 30 < bpm <= 250:
            self.values[CONFIG_OFF] = bpm

    @property
    def preset_mode(self) -> bool:
        return bool(self.values[CONFIG_OFF + 1] & _PRESET_MODE_BIT)

    @preset_mode.setter
    def preset_mode(self, v: bool) -> None:
        if v:
            self.values[CONFIG_OFF + 1] |= _PRESET_MODE_BIT
        else:
            self.values[CONFIG_OFF + 1] &= ~_PRESET_MODE_BIT & 0xFF

    @property
    def tempo_mode(self) -> bool:
        return bool(self.values[CONFIG_OFF + 1] & _TEMPO_MODE_BIT)

    @tempo_mode.setter
    def tempo_mode(self, v: bool) -> None:
        if v:
            self.values[CONFIG_OFF + 1] |= _TEMPO_MODE_BIT
        else:
            self.values[CONFIG_OFF + 1] &= ~_TEMPO_MODE_BIT & 0xFF

    def pblock(self, n: int) -> bool:
        if n < 2 or n > 6:
            return False
        return bool(self.values[CONFIG_OFF + 1] & (1 << n))

    def set_pblock(self, n: int, v: bool) -> None:
        if n < 2 or n > 6:
            return
        if v:
            self.values[CONFIG_OFF + 1] |= 1 << n
        else:
            self.values[CONFIG_OFF + 1] &= ~(1 << n) & 0xFF

    # --- 12 preset slots (each a 0-252 preset number, packed big-endian across 2 bytes) ---

    def preset_slot(self, n: int) -> int:
        return read_int_be(self.values, SONG_PRESETS_OFF + n * 2, 2)

    def set_preset_slot(self, n: int, preset_num: int) -> None:
        if not (0 <= preset_num <= 252):
            return
        write_int_be(self.values, SONG_PRESETS_OFF + n * 2, 2, preset_num)

    # --- MIDI trigger messages (167-byte form only) ---------------------------------------

    @property
    def has_extended_fields(self) -> bool:
        """False for the legacy 99-byte variant, which has no midiOn/songtemp/config2."""
        return len(self.values) > SONG_PRESETS_OFF + 24

    @property
    def midi_messages(self) -> list[MidiCell]:
        if not self.has_extended_fields:
            return []
        return midi_cells(self.values, MIDI_ON_OFF, TRIGGER_MSG_COUNT)

    # --- preset-tempo-override (167-byte form only, config2[0] bit 0) --------------------

    @property
    def preset_tempo_override(self) -> bool:
        """Song.java GetPresetTempoOverride() -- config2[0] bit 0. False (and inert) on the
        legacy 99-byte variant, which has no config2 block."""
        if not self.has_extended_fields:
            return False
        return bool(self.values[CONFIG2_OFF] & 1)

    @preset_tempo_override.setter
    def preset_tempo_override(self, v: bool) -> None:
        if not self.has_extended_fields:
            return
        if v:
            self.values[CONFIG2_OFF] |= 1
        else:
            self.values[CONFIG2_OFF] &= ~1 & 0xFF
