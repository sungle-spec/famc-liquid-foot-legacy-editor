"""IA-Switch record (type 3). Field order/offsets transcribed from IASwitch.java
SetFromSysex (~L283-378) / SetToSysex (~L380-465). 131 values (IAS_LENGTH=131,
IASWITCH_SYSEX_LENGTH=277). **No name field** -- see docs/JAR_DIVERGENCES.md; IA switches
are identified by number (0-63) only. See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

from .base import Record
from .midi import MidiCell, midi_cells

IASWITCH_COUNT = 64
MIDI_MSG_COUNT = 20

MIDI_ON_OFF = 0  # 60 values (20 msgs x 3)
MIDI_OFF_OFF = MIDI_ON_OFF + 60  # 60, 60 values
IA_TYPE_OFF = MIDI_OFF_OFF + 60  # 120, 1 value
SYNC_DEVICE_OFF = IA_TYPE_OFF + 1  # 121, 1 value
SYNC_EFFECT1_OFF = SYNC_DEVICE_OFF + 1  # 122, 1 value
SYNC_EFFECT2_OFF = SYNC_EFFECT1_OFF + 1  # 123, 1 value
CONFIG_OFF = SYNC_EFFECT2_OFF + 1  # 124, 7 values: [0]=group/global, [1]=clone, [2:7] unused

# IASwitch.java iaType constants (SetSwitchType clamps to 0 if n > 4 -- 3 and 4 are unnamed
# in the decompiled source but accepted).
IA_TYPE_STOMP = 0
IA_TYPE_MOMENTARY = 1
IA_TYPE_STEP_THRU = 2

# IASwitch.java SyncDevice constants.
SYNC_NONE = 0
SYNC_AXE_FX = 1
SYNC_LINE6 = 2
SYNC_LIQUID_TRACKS = 3


class IASwitch(Record):
    TYPE = 3

    @property
    def midi_on_messages(self) -> list[MidiCell]:
        return midi_cells(self.values, MIDI_ON_OFF, MIDI_MSG_COUNT)

    @property
    def midi_off_messages(self) -> list[MidiCell]:
        return midi_cells(self.values, MIDI_OFF_OFF, MIDI_MSG_COUNT)

    @property
    def switch_type(self) -> int:
        return self.values[IA_TYPE_OFF]

    @switch_type.setter
    def switch_type(self, v: int) -> None:
        self.values[IA_TYPE_OFF] = 0 if v > 4 else (v & 0xFF)

    @property
    def sync_device(self) -> int:
        return self.values[SYNC_DEVICE_OFF]

    @sync_device.setter
    def sync_device(self, v: int) -> None:
        self.values[SYNC_DEVICE_OFF] = v & 0xFF

    @property
    def sync_effect_id1(self) -> int:
        return self.values[SYNC_EFFECT1_OFF]

    @sync_effect_id1.setter
    def sync_effect_id1(self, v: int) -> None:
        self.values[SYNC_EFFECT1_OFF] = v & 0xFF

    @property
    def sync_effect_id2(self) -> int:
        return self.values[SYNC_EFFECT2_OFF]

    @sync_effect_id2.setter
    def sync_effect_id2(self, v: int) -> None:
        self.values[SYNC_EFFECT2_OFF] = v & 0xFF

    @property
    def group(self) -> int:
        return self.values[CONFIG_OFF] & 0xF

    @group.setter
    def group(self, v: int) -> None:
        self.values[CONFIG_OFF] = (self.values[CONFIG_OFF] & 0xF0) | (v & 0xF)

    @property
    def is_global(self) -> bool:
        return bool(self.values[CONFIG_OFF] & 0x10)

    @is_global.setter
    def is_global(self, v: bool) -> None:
        if v:
            self.values[CONFIG_OFF] |= 0x10
        else:
            self.values[CONFIG_OFF] &= ~0x10 & 0xFF

    @property
    def clone_of(self) -> int:
        """0 = not cloned; 1-64 = clones IA switch (clone_of - 1)."""
        return self.values[CONFIG_OFF + 1]

    @clone_of.setter
    def clone_of(self, v: int) -> None:
        if 0 <= v <= 64:
            self.values[CONFIG_OFF + 1] = v
