"""Maps each field of our typed model to the original editor's getter/setter for it, so the
two can be compared mechanically. Used live by scripts/oracle/compare.py (needs the JAR) and
offline by tests/test_oracle.py (uses the golden vectors it saved)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from lflegacy.codec.frame import Frame
from lflegacy.model import wrap

JAVA_CLASS = {1: "Preset", 2: "Song", 3: "IASwitch", 4: "Config", 5: "Setlist", 6: "SysexMSG"}
VALUE_COUNT = {1: 130, 2: 76, 3: 131, 4: 255, 5: 37, 6: 34}


@dataclass(frozen=True)
class Getter:
    java: str
    project: Callable[[Any], Any]  # original's value -> comparable value
    ours: Callable[[Any], Any]  # our record -> comparable value


def _u8(v):
    return v & 0xFF  # several originals return a signed Java byte


def _text(s: str) -> str:
    return "".join(c if ord(c) < 128 else "\ufffd" for c in s)


def _each(n: int, f: Callable[[Any], Any] = lambda v: v, start: int = 0):
    return lambda arr: [f(v) for v in arr[start:start + n]]


_COLOUR = {"128,128,128": 0, "0,255,0": 1, "255,0,0": 2}


def _cells(attr: str, count: int, cells: str = "midi_messages"):
    return lambda r: [getattr(c, attr) for c in getattr(r, cells)][:count]


def _midi(count: int) -> dict[str, Getter]:
    return {
        "midi.cmd": Getter("GetMidiCommand", _each(count), _cells("cmd_index", count)),
        "midi.chan": Getter("GetMidiChan", _each(count), _cells("channel", count)),
        "midi.data1": Getter("GetMidiData1", _each(count, _u8), _cells("data1", count)),
        "midi.data2": Getter("GetMidiData2", _each(count, _u8), _cells("data2", count)),
    }


def _same(java: str, attr: str, proj=lambda v: v) -> Getter:
    return Getter(java, proj, lambda r: getattr(r, attr))


def _idx(java: str, method: str, n: int, start: int = 0, proj=lambda v: v) -> Getter:
    return Getter(java, _each(n, proj, start), lambda r: [getattr(r, method)(i) for i in range(start, start + n)])


def _ia(java: str, attr: str) -> Getter:
    return Getter(
        java, lambda v: [[_u8(x) for x in bank] for bank in v],
        lambda r: [[getattr(c, attr) for c in bank] for bank in (r.midi_on_messages, r.midi_off_messages)],
    )


_EXPRESSION = {
    "exp.cmd": _idx("GetExpressionCmd", "expression_cmd", 4),
    "exp.chan": _idx("GetExpressionChan", "expression_chan", 4),
    "exp.cc": _idx("GetExpressionCC", "expression_cc", 4),
}

GETTERS: dict[int, dict[str, Getter]] = {
    1: {
        "name": _same("GetName", "name", _text),
        "buttons": Getter("GetButtonState", _each(64, _COLOUR.get),
                          lambda r: [r.button_state(i) for i in range(64)]),
        **_midi(16), **_EXPRESSION,
        "exp.min": _idx("GetExpressionMin", "expression_min", 4),
        "exp.max": _idx("GetExpressionMax", "expression_max", 4),
        "switch_preset_on_select": _same("GetSwitchPresetOnSelect", "switch_preset_on_select"),
        "tempo": _same("GetTempo", "tempo"),
        "guitar_tuning": _same("GetGuitarTuning", "guitar_tuning"),
        "preset_type": _same("GetPresetType", "preset_type_is_ia_switch", bool),
        "global_ia_override": _same("GetGlobalIAOverride", "global_ia_override"),
        "ovr.switch": _idx("GetIAOverrideSwitchNum", "ia_override_switch_num", 7),
        "ovr.on": _idx("GetIAOverrideOnOff", "ia_override_on", 7, 0, bool),
        "ovr.chan": Getter("GetIAOverrideMidiChan", _each(7),
                           lambda r: [r.ia_override_message(i).channel for i in range(7)]),
        "ovr.data1": Getter("GetIAOverrideData1", _each(7),
                            lambda r: [r.ia_override_message(i).data1 for i in range(7)]),
        "ovr.data2": Getter("GetIAOverrideData2", _each(7),
                            lambda r: [r.ia_override_message(i).data2 for i in range(7)]),
    },
    2: {
        "name": _same("GetName", "name", _text), **_midi(5),
        "tempo": _same("GetTempo", "tempo"),
        "preset_mode": _same("GetPresetMode", "preset_mode", bool),
        "tempo_mode": _same("GetTempoMode", "tempo_mode"),
        "pblock": _idx("GetPBlock", "pblock", 5, 2),
        "preset_tempo_override": _same("GetPresetTempoOverride", "preset_tempo_override"),
        "preset_slot": _idx("GetSongPreset", "preset_slot", 12),
    },
    3: {
        "midi.cmd": _ia("GetMidiCommand", "cmd_index"), "midi.chan": _ia("GetMidiChan", "channel"),
        "midi.data1": _ia("GetMidiData1", "data1"), "midi.data2": _ia("GetMidiData2", "data2"),
        "switch_type": _same("GetSwitchType", "switch_type"),
        "sync_device": _same("GetSyncDevice", "sync_device"),
        "sync_effect_id1": _same("GetSyncDeviceEffectID1", "sync_effect_id1"),
        "sync_effect_id2": _same("GetSyncDeviceEffectID2", "sync_effect_id2"),
        "group": _same("GetGroup", "group"), "is_global": _same("GetGlobal", "is_global"),
        "clone_of": _same("GetClone", "clone_of"),
    },
    4: {
        **_EXPRESSION,
        "exp.type": _idx("GetExpType", "exp_type", 4),
        "sysex_id": _same("GetSysexId", "sysex_id", _u8),
        "midi_receive_channel": _same("GetMidiReceive", "midi_receive_channel"),
        "default_mode": _same("GetDefaultMode", "default_mode"),
        "button_delay": _same("GetButtonDelay", "button_delay"),
        "print_dec": _same("GetPrintDec", "print_dec", bool),
        "device_names": Getter("GetMidiDevices", _each(16, _text),
                               lambda r: [r.midi_device_name(c) for c in range(1, 17)]),
        "device_types": _idx("GetDeviceTypes", "device_type", 16),
        "preset_select": _same("GetPresetSelect", "preset_select"),
        "pc_offsets": _idx("GetOffset", "midi_chan_pc_offset", 16, 1),
        "process_midi_cmds": _same("GetProcessMidiCmds", "process_midi_cmds"),
        "reprocess_preset": _same("GetReprocessPreset", "reprocess_preset"),
        "global_ia_mode": _same("GetGlobalIAMode", "global_ia_mode"),
        "shut_red_leds_off": _same("GetGlobalShowOFF_RED", "shut_red_leds"),
        "tap_tempo_cc": _same("GetTapTempoCC", "tap_tempo_cc"),
        "block_off_ia_switches": _same("GetGlobalBlockOffIASwitches", "block_off_ia_switches"),
        "tuner_data_source": _same("GetTunerSource", "tuner_data_source"),
        "lcd_contrast": _same("GetLCDContrast", "lcd_contrast"),
        "button_mode": _same("GetJRButtonMode", "button_mode"),
        "midi_thru": _same("GetMidiThru", "midi_thru"),
        "menu_hold_1": _same("GetMenuHoldIASwitch1", "menu_hold_ia_switch_1"),
        "menu_hold_2": _same("GetMenuHoldIASwitch2", "menu_hold_ia_switch_2"),
        "ia_multi_press": _same("GetIASwitchMultiPress", "ia_switch_multi_press"),
        "sync_mode": _same("GetSyncMode", "sync_mode"), "sync_id": _same("GetSyncID", "sync_id"),
        "song_mode_arm": _same("GetSongModeArm", "song_mode_arm"),
        "force_ia_resend": _same("GetForceIAResend", "force_ia_resend"),
        "firmware_version": _same("GetVersionNum", "firmware_version"),
    },
    5: {"name": _same("GetName", "name", _text),
        "song_slot": _idx("GetSetlistPreset", "song_slot", 20)},
    6: {"name": _same("GetName", "name", _text), "data": _same("GetSysexMSG", "data")},
}


def read_getters(frame: Frame) -> dict[str, Any]:
    rec = wrap(frame)
    return {name: g.ours(rec) for name, g in GETTERS[frame.type].items()}


# --- setters ---------------------------------------------------------------------------------


def _attr(name):
    return lambda r, v: setattr(r, name, v)


def _call(name):
    return lambda r, *a: getattr(r, name)(*a)


def _cell(attr, which=None):
    if which is None:
        return lambda r, n, v: setattr(r.midi_messages[n], attr, v)
    return lambda r, bank, n, v: setattr((r.midi_off_messages if bank else r.midi_on_messages)[n], attr, v)


_CELL_SETS = [
    ("midi.cmd", "SetMidiCommand", _cell("cmd_index"), [(0, 5), (1, 6), (2, 0), (3, 1), (4, 8)]),
    ("midi.chan", "SetMidiChan", _cell("channel"), [(0, 0), (4, 15)]),
    ("midi.data1", "SetMidiData1", _cell("data1"), [(0, 0), (4, 127)]),
    ("midi.data2", "SetMidiData2", _cell("data2"), [(0, 0), (4, 127)]),
]
_EXP_SETS = [
    ("exp.cmd", "SetExpressionCmd", _call("set_expression_cmd"), [(0, 0), (1, 4), (3, 8)]),
    ("exp.chan", "SetExpressionChan", _call("set_expression_chan"), [(0, 0), (3, 15)]),
    ("exp.cc", "SetExpressionCC", _call("set_expression_cc"), [(0, 0), (3, 127)]),
]
_NAME = ("name", "SetName", _attr("name"), [("Clean",), ("Sixteen_chars_ok",)])
_BOOL = [(True,), (False,)]

# type -> (our name, original setter, our setter, argument tuples to try)
SETTERS = {
    1: [_NAME, *_CELL_SETS, *_EXP_SETS,
        ("exp.min", "SetExpressionMin", _call("set_expression_min"), [(0, 5), (3, 127)]),
        ("exp.max", "SetExpressionMax", _call("set_expression_max"), [(0, 5), (3, 127)]),
        ("tempo", "SetTempo", _attr("tempo"), [(31,), (120,), (250,)]),
        ("guitar_tuning", "SetGuitarTuning", _attr("guitar_tuning"), [(0,), (4,), (15,)]),
        ("preset_type", "SetPresetType", _attr("preset_type_is_ia_switch"), [(1,), (0,)]),
        ("global_ia_override", "SetGlobalIAOverride", _attr("global_ia_override"), _BOOL),
        ("switch_preset_on_select", "SetSwitchPresetOnSelect", _attr("switch_preset_on_select"), _BOOL),
        ("button", "SetButtonState", _call("set_button_state"), [(0, 0), (9, 1), (63, 2)])],
    2: [_NAME, *_CELL_SETS,
        ("tempo", "setTempo", _attr("tempo"), [(31,), (120,), (250,)]),
        ("preset_mode", "setPresetMode", _attr("preset_mode"), [(1,), (0,)]),
        ("tempo_mode", "setTempoMode", _attr("tempo_mode"), _BOOL),
        ("pblock", "setPBlock", _call("set_pblock"), [(2, True), (6, False)]),
        ("preset_slot", "SetSongPreset", _call("set_preset_slot"), [(0, 0), (5, 251), (11, 130)])],
    3: [(n, j, _cell(a, "ia"), [(b, *args) for b in (0, 1) for args in sets]) for (n, j, a, sets) in (
            ("midi.cmd", "SetMidiCommand", "cmd_index", [(0, 5), (7, 1), (19, 0)]),
            ("midi.chan", "SetMidiChan", "channel", [(0, 0), (19, 15)]),
            ("midi.data1", "SetMidiData1", "data1", [(0, 0), (19, 127)]),
            ("midi.data2", "SetMidiData2", "data2", [(0, 0), (19, 127)]))] + [
        ("switch_type", "SetSwitchType", _attr("switch_type"), [(0,), (4,)]),
        ("sync_device", "SetSyncDevice", _attr("sync_device"), [(0,), (3,)]),
        ("sync_effect_id1", "SetSyncDeviceEffectID1", _attr("sync_effect_id1"), [(0,), (68,)]),
        ("sync_effect_id2", "SetSyncDeviceEffectID2", _attr("sync_effect_id2"), [(0,), (68,)]),
        ("group", "SetGroup", _attr("group"), [(0,), (15,)]),
        ("is_global", "SetGlobal", _attr("is_global"), _BOOL),
        ("clone_of", "SetClone", _attr("clone_of"), [(0,), (64,)])],
    4: [*_EXP_SETS,
        ("exp.type", "SetExpType", _call("set_exp_type"), [(0, 0), (1, 2), (2, 5)]),
        ("sysex_id", "SetSysexId", _attr("sysex_id"), [(127,), (100,)]),
        ("midi_receive_channel", "SetMidiReceive", _attr("midi_receive_channel"), [(0,), (15,)]),
        ("button_delay", "SetButtonDelay", _attr("button_delay"), [(30,), (250,)]),
        ("device_name", "SetMidiDevices", lambda r, n, s: r.set_midi_device_name(n + 1, s),
         [(0, "AXE-FX"), (15, "G-MAJOR")]),
        # Odd positions are left out: the original corrupts them (docs/JAR_DIVERGENCES.md).
        ("device_type", "SetDeviceTypes", _call("set_device_type"), [(0, 3), (14, 4)]),
        ("preset_select", "SetPresetSelect", _attr("preset_select"), [(6,), (12,)]),
        ("pc_offset", "SetOffset", _call("set_midi_chan_pc_offset"), [(1, True), (9, False), (16, True)]),
        ("process_midi_cmds", "setProcessMidiCmds", _attr("process_midi_cmds"), _BOOL),
        ("reprocess_preset", "setReprocessPreset", _attr("reprocess_preset"), _BOOL),
        ("global_ia_mode", "setGlobalIAMode", _attr("global_ia_mode"), _BOOL),
        ("shut_red_leds_off", "setGlobalShowOFF_RED", _attr("shut_red_leds"), _BOOL),
        ("tap_tempo_cc", "SetTapTempoCC", _attr("tap_tempo_cc"), [(0,), (127,)]),
        ("block_off_ia_switches", "setGlobalBlockOffIASwitches", _attr("block_off_ia_switches"), _BOOL),
        ("tuner_data_source", "SetTunerSource", _attr("tuner_data_source"), [(0,), (2,)]),
        ("lcd_contrast", "SetLCDContrast", _attr("lcd_contrast"), [(0,), (55,)]),
        ("button_mode", "SetJRButtonMode", _attr("button_mode"), [(0,), (3,)]),
        ("midi_thru", "setMidiThru", _attr("midi_thru"), _BOOL),
        ("menu_hold_1", "SetMenuHoldIASwitch1", _attr("menu_hold_ia_switch_1"), [(0,), (64,)]),
        ("menu_hold_2", "SetMenuHoldIASwitch2", _attr("menu_hold_ia_switch_2"), [(0,), (64,)]),
        ("ia_multi_press", "SetIASwitchMultiPress", _attr("ia_switch_multi_press"), [(0,), (2,)]),
        ("sync_mode", "SetSyncMode", _attr("sync_mode"), [(0,), (3,)]),
        ("sync_id", "SetSyncID", _attr("sync_id"), [(0,), (20,)]),
        ("song_mode_arm", "setSongModeArm", _attr("song_mode_arm"), _BOOL),
        ("force_ia_resend", "SetForceIAResend", _attr("force_ia_resend"), _BOOL)],
    5: [_NAME, ("song_slot", "SetSetlistPreset", _call("set_song_slot"), [(0, 0), (19, 99)])],
    6: [_NAME, ("link", "SetLink", _attr("link"), [(0,), (140,)])],
}

# type -> original method that blanks a record (Config is deliberately absent; see model/blank.py)
CLEAR = {1: "ClearPreset", 2: "ClearSong", 3: "ClearIASwitch", 5: "ClearSetlist", 6: "ClearSysexMSG"}

_CELL_REGIONS = {1: [(52, 16)], 2: [(42, 5)], 3: [(0, 20), (60, 20)]}  # (offset, count)


def canonical(type_: int, values: list[int]) -> list[int]:
    """The original tidies some regions as it emits (unused MIDI cells become 70 00 00, Config's
    tail padding becomes zero). We deliberately preserve bytes instead, so level that out."""
    v = list(values)
    for off, count in _CELL_REGIONS.get(type_, []):
        for i in range(off, off + count * 3, 3):
            if v[i] >> 4 < 6 or v[i] >> 4 == 7:
                v[i:i + 3] = [0x70, 0, 0]
    if type_ == 4:
        v[233:] = [0] * 22
    return v


def apply_setter(type_: int, values: list[int], name: str, args) -> list[int]:
    fn = next(s[2] for s in SETTERS[type_] if s[0] == name)
    frame = Frame.new(type_, 0, list(values))
    fn(wrap(frame), *[a.replace("_", " ") if isinstance(a, str) else a for a in args])
    return canonical(type_, frame.values)


@dataclass
class SetterCase:
    frame: Frame
    name: str
    java_name: str
    args: tuple

    @property
    def java(self) -> str:
        return " ".join([self.java_name, *(str(a).lower() if isinstance(a, bool) else str(a) for a in self.args)])

    def payload(self, wire: bytes) -> list[int]:
        start = {1: 13, 2: 10, 3: 10, 4: 9, 5: 10, 6: 11}[self.frame.type]
        n = VALUE_COUNT[self.frame.type]
        vals = [(wire[start + 2 * i] << 4) | wire[start + 2 * i + 1] for i in range(n)]
        return canonical(self.frame.type, vals)

    def apply(self) -> list[int]:
        return apply_setter(self.frame.type, self.frame.values, self.name, self.args)


def valid_frame(frame: Frame) -> Frame:
    """The original repairs out-of-range bytes as it LOADS a record, which would swamp a setter
    comparison; start setters from bytes it accepts unchanged."""
    v = list(frame.values)
    if frame.type == 1:
        v[49] = 120  # tempo
        for i in range(32, 40, 2):
            v[i] = 0x80 | (v[i] & 0x7F)
    elif frame.type == 4:
        v[162] = 6  # preset button mode
        for i in range(6, 14, 2):
            v[i] = 0x80 | (v[i] & 0x7F)
    elif frame.type == 6:
        v[33] = v[32]  # the link slot and its duplicate
    return Frame.new(frame.type, 0, canonical(frame.type, v))


def setter_cases(frame: Frame) -> list[SetterCase]:
    frame = valid_frame(frame)
    return [SetterCase(frame, n, j, a) for n, j, _f, argsets in SETTERS[frame.type] for a in argsets]
