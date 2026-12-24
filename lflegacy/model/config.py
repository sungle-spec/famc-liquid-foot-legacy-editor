"""Config record (type 4): the single global-settings block. Field order/offsets
transcribed from Config.java SetFromSysex (~L550-825) / SetToSysex (~L827-1130). 255 values
(configLength=255, CONFIG_SYSEX_LENGTH=524). No record number -- there is exactly one
Config record. See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from .base import Record, read_ascii, write_ascii

LAST_PRESET_OFF = 0  # 2 values
EXP_TYPE_OFF = LAST_PRESET_OFF + 2  # 2, 4 values
EXPRESSION_OFF = EXP_TYPE_OFF + 4  # 6, 8 values (4 pedals x 2, same shape as Preset.expression)
EXP_CAL_HI_OFF = EXPRESSION_OFF + 8  # 14, 8 values
EXP_CAL_LO_OFF = EXP_CAL_HI_OFF + 8  # 22, 8 values
SYSEX_ID_OFF = EXP_CAL_LO_OFF + 8  # 30
MIDI_RECEIVE_CHAN_OFF = SYSEX_ID_OFF + 1  # 31
DEFAULT_MODE_OFF = MIDI_RECEIVE_CHAN_OFF + 1  # 32
BUTTON_DELAY_OFF = DEFAULT_MODE_OFF + 1  # 33
PRINT_DEC_OFF = BUTTON_DELAY_OFF + 1  # 34
MIDI_DEVICES_OFF = PRINT_DEC_OFF + 1  # 35, 119 values (17 x 7-char names; slot 0 = "NO MIDI")
DEVICE_TYPES_OFF = MIDI_DEVICES_OFF + 119  # 154, 8 values (16 nibble-packed device-type codes)
PRESET_SELECT_OFF = DEVICE_TYPES_OFF + 8  # 162 (6 or 12 -- button-count mode)
VER_MAJOR_OFF = PRESET_SELECT_OFF + 1  # 163
VER_MINOR_OFF = VER_MAJOR_OFF + 1  # 164
ATTACHMENTS_OFF = VER_MINOR_OFF + 1  # 165, 4 values
EXPRESSION_EXTENDED_OFF = ATTACHMENTS_OFF + 4  # 169, 32 values
ALLOW_MIDI_CMDS_OFF = EXPRESSION_EXTENDED_OFF + 32  # 201
CURRENT_PRESET_OFF = ALLOW_MIDI_CMDS_OFF + 1  # 202, 2 values
CURRENT_SONG_OFF = CURRENT_PRESET_OFF + 2  # 204
CURRENT_SETLIST_OFF = CURRENT_SONG_OFF + 1  # 205
CURRENT_PATCH_OFF = CURRENT_SETLIST_OFF + 1  # 206
LAST_MODE_OFF = CURRENT_PATCH_OFF + 1  # 207
MIDI_CHAN_PC_OFFSETS_OFF = LAST_MODE_OFF + 1  # 208, 2 values (16 channel bits across 2 bytes)
GLOBAL_IA_MODE_OFF = MIDI_CHAN_PC_OFFSETS_OFF + 2  # 210
SHOW_OFF_RED_OFF = GLOBAL_IA_MODE_OFF + 1  # 211
TAP_TEMPO_CC_OFF = SHOW_OFF_RED_OFF + 1  # 212
BLOCK_OFF_IA_SWITCHES_OFF = TAP_TEMPO_CC_OFF + 1  # 213
TUNER_DATA_SOURCE_OFF = BLOCK_OFF_IA_SWITCHES_OFF + 1  # 214
LCD_CONTRAST_OFF = TUNER_DATA_SOURCE_OFF + 1  # 215
BUTTON_MODE_OFF = LCD_CONTRAST_OFF + 1  # 216 (JR-only button-layout mode)
MIDI_THRU_OFF = BUTTON_MODE_OFF + 1  # 217
MENU_HOLD_IA1_OFF = MIDI_THRU_OFF + 1  # 218
MENU_HOLD_IA2_OFF = MENU_HOLD_IA1_OFF + 1  # 219
IA_MULTI_PRESS_OFF = MENU_HOLD_IA2_OFF + 1  # 220
SYNC_MODE_OFF = IA_MULTI_PRESS_OFF + 1  # 221
SYNC_ID_OFF = SYNC_MODE_OFF + 1  # 222
SONG_MODE_ARM_OFF = SYNC_ID_OFF + 1  # 223
FORCE_IA_RESEND_OFF = SONG_MODE_ARM_OFF + 1  # 224
GLOBAL_IA_STATES_OFF = FORCE_IA_RESEND_OFF + 1  # 225, 8 values
# 233..254: 22 zero-padding values (Config.java SetToSysex ~L1117-1123), preserved verbatim.

MIDI_DEVICE_SLOT_LEN = 7
MIDI_DEVICE_SLOTS = 17  # slot 0 = "NO MIDI" placeholder; slots 1-16 = MIDI channels 1-16

MODEL_PRO = 0
MODEL_JR = 5


def _bool_prop(offset: int):
    def getter(self) -> bool:
        return self.values[offset] != 0

    def setter(self, v: bool) -> None:
        self.values[offset] = 1 if v else 0

    return property(getter, setter)


def _byte_prop(offset: int):
    def getter(self) -> int:
        return self.values[offset]

    def setter(self, v: int) -> None:
        self.values[offset] = v & 0xFF

    return property(getter, setter)


class Config(Record):
    TYPE = 4

    # --- identity / model detection -------------------------------------------------------

    @property
    def sysex_id(self) -> int:
        return self.values[SYSEX_ID_OFF]

    @sysex_id.setter
    def sysex_id(self, v: int) -> None:
        if 0 <= v <= 255:
            self.values[SYSEX_ID_OFF] = v

    fw_ver_major = _byte_prop(VER_MAJOR_OFF)
    fw_ver_minor = _byte_prop(VER_MINOR_OFF)

    @property
    def firmware_version(self) -> int:
        """`verMajor*100 + verMinor`, matching Config.java GetVersionNum()."""
        return self.values[VER_MAJOR_OFF] * 100 + self.values[VER_MINOR_OFF]

    # --- MIDI ------------------------------------------------------------------------------

    midi_receive_channel = _byte_prop(MIDI_RECEIVE_CHAN_OFF)

    @property
    def midi_thru(self) -> bool:
        """Stored INVERTED: 0 = thru allowed, 1 = blocked. Config.java GetMidiThru/setMidiThru
        (~L111-117); confirmed by running the original class (scripts/oracle)."""
        return self.values[MIDI_THRU_OFF] != 1

    @midi_thru.setter
    def midi_thru(self, v: bool) -> None:
        self.values[MIDI_THRU_OFF] = 0 if v else 1

    tap_tempo_cc = _byte_prop(TAP_TEMPO_CC_OFF)

    def midi_device_name(self, channel: int) -> str:
        """channel: 1-16."""
        if not 1 <= channel <= 16:
            raise ValueError("channel must be 1-16")
        off = MIDI_DEVICES_OFF + channel * MIDI_DEVICE_SLOT_LEN
        return read_ascii(self.values, off, MIDI_DEVICE_SLOT_LEN)

    def set_midi_device_name(self, channel: int, name: str) -> None:
        if not 1 <= channel <= 16:
            raise ValueError("channel must be 1-16")
        off = MIDI_DEVICES_OFF + channel * MIDI_DEVICE_SLOT_LEN
        write_ascii(self.values, off, MIDI_DEVICE_SLOT_LEN, name)

    def device_type(self, channel_index: int) -> int:
        """channel_index: 0-15. Two nibble-packed device-type codes per byte."""
        byte_i, hi = divmod(channel_index, 2)
        v = self.values[DEVICE_TYPES_OFF + byte_i]
        return (v >> 4) if hi == 0 else (v & 0xF)

    def set_device_type(self, channel_index: int, code: int) -> None:
        byte_i, hi = divmod(channel_index, 2)
        cur = self.values[DEVICE_TYPES_OFF + byte_i]
        if hi == 0:
            self.values[DEVICE_TYPES_OFF + byte_i] = (code << 4) | (cur & 0xF)
        else:
            self.values[DEVICE_TYPES_OFF + byte_i] = (cur & 0xF0) | (code & 0xF)

    def midi_chan_pc_offset(self, channel: int) -> bool:
        """channel: 1-16."""
        if not 1 <= channel <= 16:
            raise ValueError("channel must be 1-16")
        idx, bit = (0, channel - 1) if channel < 9 else (1, channel - 9)
        return bool(self.values[MIDI_CHAN_PC_OFFSETS_OFF + idx] & (1 << bit))

    def set_midi_chan_pc_offset(self, channel: int, v: bool) -> None:
        if not 1 <= channel <= 16:
            raise ValueError("channel must be 1-16")
        idx, bit = (0, channel - 1) if channel < 9 else (1, channel - 9)
        if v:
            self.values[MIDI_CHAN_PC_OFFSETS_OFF + idx] |= 1 << bit
        else:
            self.values[MIDI_CHAN_PC_OFFSETS_OFF + idx] &= ~(1 << bit) & 0xFF

    # --- display / behaviour -----------------------------------------------------------

    @property
    def process_midi_cmds(self) -> bool:
        """Config.java GetProcessMidiCmds() -- allowMidiCmds bit 0."""
        return bool(self.values[ALLOW_MIDI_CMDS_OFF] & 0x1)

    @process_midi_cmds.setter
    def process_midi_cmds(self, v: bool) -> None:
        if v:
            self.values[ALLOW_MIDI_CMDS_OFF] |= 0x1
        else:
            self.values[ALLOW_MIDI_CMDS_OFF] &= ~0x1 & 0xFF

    @property
    def reprocess_preset(self) -> bool:
        """Config.java GetReprocessPreset() -- allowMidiCmds bit 1."""
        return bool(self.values[ALLOW_MIDI_CMDS_OFF] & 0x2)

    @reprocess_preset.setter
    def reprocess_preset(self, v: bool) -> None:
        if v:
            self.values[ALLOW_MIDI_CMDS_OFF] |= 0x2
        else:
            self.values[ALLOW_MIDI_CMDS_OFF] &= ~0x2 & 0xFF

    default_mode = _byte_prop(DEFAULT_MODE_OFF)
    button_delay = _byte_prop(BUTTON_DELAY_OFF)
    print_dec = _bool_prop(PRINT_DEC_OFF)
    lcd_contrast = _byte_prop(LCD_CONTRAST_OFF)
    button_mode = _byte_prop(BUTTON_MODE_OFF)  # JR-only 0-3 button-layout mode
    global_ia_mode = _bool_prop(GLOBAL_IA_MODE_OFF)
    # Original UI: "Shut RED LEDS OFF". The Java accessor is misleadingly named
    # GetGlobalShowOFF_RED; True means red LEDs are NOT lit.
    shut_red_leds = _bool_prop(SHOW_OFF_RED_OFF)
    block_off_ia_switches = _bool_prop(BLOCK_OFF_IA_SWITCHES_OFF)
    tuner_data_source = _byte_prop(TUNER_DATA_SOURCE_OFF)
    menu_hold_ia_switch_1 = _byte_prop(MENU_HOLD_IA1_OFF)
    menu_hold_ia_switch_2 = _byte_prop(MENU_HOLD_IA2_OFF)
    ia_switch_multi_press = _byte_prop(IA_MULTI_PRESS_OFF)
    sync_mode = _byte_prop(SYNC_MODE_OFF)
    sync_id = _byte_prop(SYNC_ID_OFF)
    song_mode_arm = _bool_prop(SONG_MODE_ARM_OFF)

    @property
    def force_ia_resend(self) -> bool:
        return self.values[FORCE_IA_RESEND_OFF] == 1  # exactly 1, per Config.java ~L131

    @force_ia_resend.setter
    def force_ia_resend(self, v: bool) -> None:
        self.values[FORCE_IA_RESEND_OFF] = 1 if v else 0

    @property
    def preset_select(self) -> int:
        """6 or 12 -- the physical preset-button-count mode."""
        v = self.values[PRESET_SELECT_OFF]
        return v if v in (6, 12) else 6

    @preset_select.setter
    def preset_select(self, v: int) -> None:
        if v in (6, 12):
            self.values[PRESET_SELECT_OFF] = v

    # --- current-state snapshot (what the device had selected at save time) --------------

    @property
    def current_preset(self) -> int:
        from .base import read_int_be

        return read_int_be(self.values, CURRENT_PRESET_OFF, 2)

    current_song = _byte_prop(CURRENT_SONG_OFF)
    current_setlist = _byte_prop(CURRENT_SETLIST_OFF)
    current_patch = _byte_prop(CURRENT_PATCH_OFF)
    last_mode = _byte_prop(LAST_MODE_OFF)

    # --- expression pedals (4 pedals: cmd+7/chan, CC -- same shape as Preset.expression) --

    def expression_cmd(self, pedal: int) -> int:
        nib = (self.values[EXPRESSION_OFF + pedal * 2] >> 4) & 0xF
        return 0 if nib == 0 else nib - 7

    def set_expression_cmd(self, pedal: int, cmd: int) -> None:
        chan = self.values[EXPRESSION_OFF + pedal * 2] & 0xF
        if cmd == 0:  # Config.java SetToSysex (~L859-863) emits a whole zero byte for "none"
            self.values[EXPRESSION_OFF + pedal * 2] = 0
        else:
            self.values[EXPRESSION_OFF + pedal * 2] = (((cmd + 7) & 0xF) << 4) | chan

    def expression_chan(self, pedal: int) -> int:
        return self.values[EXPRESSION_OFF + pedal * 2] & 0xF

    def set_expression_chan(self, pedal: int, chan: int) -> None:
        nib = (self.values[EXPRESSION_OFF + pedal * 2] >> 4) & 0xF
        self.values[EXPRESSION_OFF + pedal * 2] = (nib << 4) | (chan & 0xF)

    def expression_cc(self, pedal: int) -> int:
        return self.values[EXPRESSION_OFF + pedal * 2 + 1]

    def set_expression_cc(self, pedal: int, cc: int) -> None:
        self.values[EXPRESSION_OFF + pedal * 2 + 1] = cc & 0x7F

    def exp_type(self, pedal: int) -> int:
        return self.values[EXP_TYPE_OFF + pedal]

    def set_exp_type(self, pedal: int, v: int) -> None:
        """All six constants.EXPRESSION_MODES are valid on all four pedals. (Config.java's own
        range check tests the pedal number instead of the value, which silently blocks pedal 4;
        we don't copy that -- see docs/JAR_DIVERGENCES.md.)"""
        if 0 <= v <= 5:
            self.values[EXP_TYPE_OFF + pedal] = v

    # --- IA initial states snapshot (8 bytes = 64 bits, same shape as Preset buttons) ----

    def global_ia_state_byte(self, i: int) -> int:
        return self.values[GLOBAL_IA_STATES_OFF + i]

    def set_global_ia_state_byte(self, i: int, v: int) -> None:
        self.values[GLOBAL_IA_STATES_OFF + i] = v & 0xFF
