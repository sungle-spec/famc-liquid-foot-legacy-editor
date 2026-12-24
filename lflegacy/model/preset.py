"""Preset record (type 1). Field order/offsets transcribed from Preset.java SetFromSysex
(~L394-505) / SetToSysex (~L507-604). 130 values total (PRESET_SYSEX_LENGTH=278,
pLength=130). See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from .base import Record, read_ascii, write_ascii
from .midi import MidiCell, midi_cells

PRESET_COUNT = 252  # Preset.java presetMax=251 (0-indexed) -> 252 presets
NAME_LEN = 16

NAME_OFF = 0
GREEN_BUTTONS_OFF = NAME_OFF + NAME_LEN  # 16, 8 values (64 buttons as 8x8 bitmask)
RED_BUTTONS_OFF = GREEN_BUTTONS_OFF + 8  # 24, 8 values
EXPRESSION_OFF = RED_BUTTONS_OFF + 8  # 32, 8 values (4 pedals x 2)
EXP_MIN_OFF = EXPRESSION_OFF + 8  # 40, 4 values
EXP_MAX_OFF = EXP_MIN_OFF + 4  # 44, 4 values
CONFIG_OFF = EXP_MAX_OFF + 4  # 48, 4 values
MIDI_ON_OFF = CONFIG_OFF + 4  # 52, 48 values (16 msgs x 3)
IA_OVERRIDE_OFF = MIDI_ON_OFF + 48  # 100, 30 values (7 slots x 4 + 2 pad)

MIDI_ON_COUNT = 16
IA_OVERRIDE_SLOTS = 7  # IAOverrideSwitchNum/... all check `n < 0 | n > 6`
EXP_PEDAL_COUNT = 4

BUTTON_OFF, BUTTON_GREEN, BUTTON_RED = 0, 1, 2


class Preset(Record):
    TYPE = 1

    # --- name ---------------------------------------------------------------------------

    @property
    def name(self) -> str:
        return read_ascii(self.values, NAME_OFF, NAME_LEN)

    @name.setter
    def name(self, text: str) -> None:
        write_ascii(self.values, NAME_OFF, NAME_LEN, text)

    # --- IA initial-state buttons (64 buttons, 8 bytes each of green/red bitmasks) --------

    def button_state(self, n: int) -> int:
        """BUTTON_OFF / BUTTON_GREEN / BUTTON_RED for IA-switch initial state n (0-63)."""
        byte_i, bit = divmod(n, 8)
        mask = 1 << bit
        if self.values[GREEN_BUTTONS_OFF + byte_i] & mask:
            return BUTTON_GREEN
        if self.values[RED_BUTTONS_OFF + byte_i] & mask:
            return BUTTON_RED
        return BUTTON_OFF

    def set_button_state(self, n: int, state: int) -> None:
        byte_i, bit = divmod(n, 8)
        mask = 1 << bit
        self.values[GREEN_BUTTONS_OFF + byte_i] &= ~mask & 0xFF
        self.values[RED_BUTTONS_OFF + byte_i] &= ~mask & 0xFF
        if state == BUTTON_GREEN:
            self.values[GREEN_BUTTONS_OFF + byte_i] |= mask
        elif state == BUTTON_RED:
            self.values[RED_BUTTONS_OFF + byte_i] |= mask

    # --- expression pedal overrides (4 pedals: cmd+7/chan, CC, min, max) -----------------

    def expression_cmd(self, pedal: int) -> int:
        nib = (self.values[EXPRESSION_OFF + pedal * 2] >> 4) & 0xF
        return 0 if nib == 0 else nib - 7

    def set_expression_cmd(self, pedal: int, cmd: int) -> None:
        chan = self.values[EXPRESSION_OFF + pedal * 2] & 0xF
        nib = (cmd + 7) & 0xF
        self.values[EXPRESSION_OFF + pedal * 2] = (nib << 4) | chan
        if nib == 7:  # cmd == 0 -> "none": also clears channel and CC (Preset.java L291-294)
            self.values[EXPRESSION_OFF + pedal * 2] = 0x70
            self.values[EXPRESSION_OFF + pedal * 2 + 1] = 0

    def expression_chan(self, pedal: int) -> int:
        return self.values[EXPRESSION_OFF + pedal * 2] & 0xF

    def set_expression_chan(self, pedal: int, chan: int) -> None:
        nib = (self.values[EXPRESSION_OFF + pedal * 2] >> 4) & 0xF
        if self.expression_cmd(pedal) == 0:
            chan = 0  # Preset.java SetExpressionChan (~L265): an unused pedal has no channel
        self.values[EXPRESSION_OFF + pedal * 2] = (nib << 4) | (chan & 0xF)

    def expression_cc(self, pedal: int) -> int:
        return self.values[EXPRESSION_OFF + pedal * 2 + 1]

    def set_expression_cc(self, pedal: int, cc: int) -> None:
        self.values[EXPRESSION_OFF + pedal * 2 + 1] = cc & 0x7F

    def expression_min(self, pedal: int) -> int:
        return self.values[EXP_MIN_OFF + pedal]

    def set_expression_min(self, pedal: int, v: int) -> None:
        self.values[EXP_MIN_OFF + pedal] = v & 0x7F

    def expression_max(self, pedal: int) -> int:
        return self.values[EXP_MAX_OFF + pedal]

    def set_expression_max(self, pedal: int, v: int) -> None:
        self.values[EXP_MAX_OFF + pedal] = v & 0x7F

    # --- config[4]: switchPresetOnSelect, tempo, guitarTuning, presetType/globalIAOverride

    @property
    def switch_preset_on_select(self) -> bool:
        return self.values[CONFIG_OFF] != 0

    @switch_preset_on_select.setter
    def switch_preset_on_select(self, v: bool) -> None:
        self.values[CONFIG_OFF] = 1 if v else 0

    @property
    def tempo(self) -> int:
        """Below 31 means "unset"; the original shows that as 100 (Preset.java ~L488)."""
        t = self.values[CONFIG_OFF + 1]
        return t if t >= 31 else 100

    @tempo.setter
    def tempo(self, bpm: int) -> None:
        self.values[CONFIG_OFF + 1] = bpm if 30 < bpm < 251 else 0

    @property
    def guitar_tuning(self) -> int:
        return self.values[CONFIG_OFF + 2] & 0xF

    @guitar_tuning.setter
    def guitar_tuning(self, v: int) -> None:
        self.values[CONFIG_OFF + 2] = (self.values[CONFIG_OFF + 2] & 0xF0) | (v & 0xF)

    @property
    def preset_type_is_ia_switch(self) -> bool:
        return bool(self.values[CONFIG_OFF + 3] & 0x4)

    @preset_type_is_ia_switch.setter
    def preset_type_is_ia_switch(self, v: bool) -> None:
        if v:
            self.values[CONFIG_OFF + 3] |= 0x4
        else:
            self.values[CONFIG_OFF + 3] &= ~0x4 & 0xFF

    @property
    def global_ia_override(self) -> bool:
        return bool(self.values[CONFIG_OFF + 3] & 0x8)

    @global_ia_override.setter
    def global_ia_override(self, v: bool) -> None:
        if v:
            self.values[CONFIG_OFF + 3] |= 0x8
        else:
            self.values[CONFIG_OFF + 3] &= ~0x8 & 0xFF

    # --- MIDI messages (16 slots) and IA overrides (7 slots) -----------------------------

    @property
    def midi_messages(self) -> list[MidiCell]:
        return midi_cells(self.values, MIDI_ON_OFF, MIDI_ON_COUNT)

    def ia_override_switch_num(self, n: int) -> int:
        return self.values[IA_OVERRIDE_OFF + n * 4] & 0x1F

    def set_ia_override_switch_num(self, n: int, switch_num: int) -> None:
        base = self.values[IA_OVERRIDE_OFF + n * 4] & 0x80
        self.values[IA_OVERRIDE_OFF + n * 4] = base | (switch_num & 0x1F)

    def ia_override_on(self, n: int) -> bool:
        return bool(self.values[IA_OVERRIDE_OFF + n * 4] & 0x80)

    def set_ia_override_on(self, n: int, on: bool) -> None:
        base = self.values[IA_OVERRIDE_OFF + n * 4] & 0x1F
        self.values[IA_OVERRIDE_OFF + n * 4] = base | (0x80 if on else 0)

    def ia_override_message(self, n: int) -> MidiCell:
        """The MIDI-command triple for IA-override slot n starts one value in (the first
        value of the slot is the switch-num/on-off byte, not part of the 3-byte cell)."""
        return MidiCell(self.values, IA_OVERRIDE_OFF + n * 4 + 1)
