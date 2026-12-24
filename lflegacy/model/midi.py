"""3-byte MIDI message cell codec and command/special-command name tables.

Every MIDI-message slot (Preset.midiOn, Preset.iaoverride, Song.midiOn, IASwitch.midiOn/
midiOff) is 3 logical bytes: `[cmd_nibble << 4 | channel_nibble, data1, data2]`.
`cmd_nibble = cmd_index + 6` (`Preset.java` GetMidiCommand/SetMidiCommand,
~L352-377); expression-pedal cells use `+7` instead (`Preset.java`
GetExpressionCmd/SetExpressionCmd, ~L272-296). See docs/LEGACY_PROTOCOL.md#midi-command-encoding.
"""
from __future__ import annotations

from dataclasses import dataclass

CMD_SPECIAL = 0
CMD_NONE = 1
CMD_NOTE_OFF = 2
CMD_NOTE_ON = 3
CMD_PRESSURE = 4
CMD_CC = 5
CMD_PC = 6
CMD_PRESSURE2 = 7
CMD_PITCH = 8
CMD_SYSEX = 9

# ComboMidiChanEditor.java L23 `commands` array, index-for-index.
CMD_NAMES: dict[int, str] = {
    CMD_SPECIAL: "SPECIAL",
    CMD_NONE: "NO MIDI COMMAND",
    CMD_NOTE_OFF: "NOTE OFF",
    CMD_NOTE_ON: "NOTE ON",
    CMD_PRESSURE: "PRESSURE",
    CMD_CC: "CC #",
    CMD_PC: "PC #",
    CMD_PRESSURE2: "PRESSURE #2",
    CMD_PITCH: "PITCH",
    CMD_SYSEX: "SYSEX",
}

# ComboMidiChanEditor.java L26 `specialcommands`, used when cmd_index == CMD_SPECIAL.
SPECIAL_COMMANDS: list[str] = [
    "TUNER",
    "STEP",
    "IA Page Set (2nd)",
    "IA Link",
    "IA GRP",
    "Blast chan 1-16",
    "SYSEX BLK",
    "Tap Tempo",
    "Delay (ms)",
    "Exp #1 CC Change",
    "Exp #2 CC Change",
    "Set Tempo",
    "Button Mode",
    "Resend EXP Values",
    "Prev Preset",
    "External Sync",
]

# The nibble value that decodes to CMD_NONE regardless of the +6 formula (nibble 0x7, whole
# byte 0x70 = 112) -- the encoding ClearPreset()/ClearSong() use to fill "no command" slots.
EMPTY_CMD_NIBBLE = 7
EMPTY_MIDI_BYTE0 = (EMPTY_CMD_NIBBLE << 4)  # 0x70 / 112


class MidiCell:
    """A view over one 3-logical-byte MIDI message slot within a parent record's `values`.

    `offset` is the index of the slot's first value. Mutating a MidiCell mutates the parent
    record's `values` list in place (no copy).
    """

    __slots__ = ("values", "offset")

    def __init__(self, values: list[int], offset: int):
        self.values = values
        self.offset = offset

    @property
    def _byte0(self) -> int:
        return self.values[self.offset] & 0xFF

    @_byte0.setter
    def _byte0(self, v: int) -> None:
        self.values[self.offset] = v & 0xFF

    @property
    def cmd_index(self) -> int:
        nib = (self._byte0 >> 4) & 0xF
        if nib < 6 or nib == EMPTY_CMD_NIBBLE:
            return CMD_NONE
        return nib - 6

    @cmd_index.setter
    def cmd_index(self, idx: int) -> None:
        if idx < 0 or idx > 9:
            raise ValueError("cmd_index must be 0-9")
        nib = (idx + 6) & 0xF
        if nib == EMPTY_CMD_NIBBLE:
            # SetMidiCommand()'s own cleanup: selecting "no command" also clears channel/data.
            self._byte0 = EMPTY_MIDI_BYTE0
            self.data1 = 0
            self.data2 = 0
        else:
            self._byte0 = (nib << 4) | self.channel

    @property
    def channel(self) -> int:
        return self._byte0 & 0xF

    @channel.setter
    def channel(self, ch: int) -> None:
        self._byte0 = (self._byte0 & 0xF0) | (ch & 0xF)

    @property
    def data1(self) -> int:
        return self.values[self.offset + 1] & 0xFF

    @data1.setter
    def data1(self, v: int) -> None:
        self.values[self.offset + 1] = v & 0xFF

    @property
    def data2(self) -> int:
        return self.values[self.offset + 2] & 0xFF

    @data2.setter
    def data2(self, v: int) -> None:
        self.values[self.offset + 2] = v & 0xFF

    @property
    def cmd_name(self) -> str:
        return CMD_NAMES.get(self.cmd_index, "?")

    def is_empty(self) -> bool:
        return self.cmd_index == CMD_NONE

    def clear(self) -> None:
        self.cmd_index = CMD_NONE


# --- what the Data 1 / Data 2 columns mean ----------------------------------------------------
#
# The stored bytes are not always what the original shows. MidiCommandTable.java translates them
# using the target channel's *device name* and its "preset display offset" checkbox (GLOBAL tab).

# SPECIAL sub-command indices with their own Data 2 rules (setMidiData2, ~L350-400).
SPECIAL_SYSEX_BLK = 6
_SPECIAL_DATA2_RANGE = {7: (31, 250), 8: (1, 250), 9: (1, 128), 10: (1, 128)}


@dataclass(frozen=True)
class FieldSpec:
    """How to present one data column: inclusive range, or unused for this command."""

    used: bool
    lo: int = 0
    hi: int = 127


UNUSED = FieldSpec(False)


def wide_program_max(device_name: str) -> int | None:
    """Highest program for devices the original addresses with a two-byte (Data 1:Data 2)
    program number, else None. "AXE-FX" matches as a prefix, "ECLIPSE" exactly."""
    if device_name.startswith("AXE-FX"):
        return 383
    if device_name.strip().upper() == "ECLIPSE":
        return 999
    return None


def data1_spec(cell: "MidiCell", device_name: str = "", offset: bool = False) -> FieldSpec:
    if cell.cmd_index in (CMD_NONE, CMD_SPECIAL):
        return UNUSED
    if cell.cmd_index == CMD_PC:
        shift = int(offset)
        return FieldSpec(True, shift, (wide_program_max(device_name) or 127) + shift)
    return FieldSpec(True)


def data2_spec(cell: "MidiCell") -> FieldSpec:
    if cell.cmd_index in (CMD_NONE, CMD_PC):
        return UNUSED
    if cell.cmd_index == CMD_SPECIAL:
        if cell.data1 == SPECIAL_SYSEX_BLK:
            return FieldSpec(True, 1, 140)  # shown 1-based, stored 0-based
        return FieldSpec(True, *_SPECIAL_DATA2_RANGE.get(cell.data1, (0, 127)))
    return FieldSpec(True)


def shown_data1(cell: "MidiCell", device_name: str = "", offset: bool = False) -> int:
    if cell.cmd_index != CMD_PC:
        return cell.data1
    stored = cell.data1
    if wide_program_max(device_name) is not None:
        stored = (cell.data1 << 8) | cell.data2
    return stored + int(offset)


def store_data1(cell: "MidiCell", shown: int, device_name: str = "", offset: bool = False) -> None:
    if cell.cmd_index != CMD_PC:
        cell.data1 = shown
        return
    stored = max(0, shown - int(offset))
    if wide_program_max(device_name) is not None:
        cell.data1, cell.data2 = stored >> 8, stored & 0xFF
    else:
        cell.data1 = stored


def shown_data2(cell: "MidiCell") -> int:
    return cell.data2 + 1 if cell.cmd_index == CMD_SPECIAL and cell.data1 == SPECIAL_SYSEX_BLK else cell.data2


def store_data2(cell: "MidiCell", shown: int) -> None:
    is_block = cell.cmd_index == CMD_SPECIAL and cell.data1 == SPECIAL_SYSEX_BLK
    cell.data2 = max(0, shown - 1) if is_block else shown


def midi_cells(values: list[int], base_offset: int, count: int) -> list[MidiCell]:
    """A list of `count` consecutive 3-value MidiCells starting at `base_offset`."""
    return [MidiCell(values, base_offset + i * 3) for i in range(count)]


def normalize_empty_cells(values: list[int], base_offset: int, count: int) -> None:
    """Force any slot whose command nibble is invalid/empty (<6, or ==7) to the canonical
    (0x70, 0, 0) encoding. Mirrors the cleanup pass `Preset.SetToSysex` (~L577-583) and
    `IASwitch.SetToSysex` (~L398-409) run just before emitting -- opt-in here (call it
    explicitly before a device write), never automatic, so editing one field never silently
    rewrites unrelated slots."""
    for cell in midi_cells(values, base_offset, count):
        if cell.is_empty():
            cell.clear()
