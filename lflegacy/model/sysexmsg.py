"""SysexMsg record (type 6): a user-programmable library of sysex messages presets/IA
switches can trigger via the SYSEX BLK special command. Field order/offsets transcribed
from SysexMSG.java SetFromSysex (~L99-176) / SetToSysex (~L178-231). 34 values (sLength=34,
SYSEX_MSG_LENGTH=84). The second trailing slot is a dead duplicate of `link`, not a real
"datalength" field -- see docs/JAR_DIVERGENCES.md."""
from __future__ import annotations

from .base import Record, read_ascii, write_ascii

SYSEXMSG_COUNT = 140
DATA_LEN = 16
NAME_LEN = 16

DATA_OFF = 0
NAME_OFF = DATA_LEN  # 16
LINK_OFF = NAME_OFF + NAME_LEN  # 32
LINK_DUP_OFF = LINK_OFF + 1  # 33 -- always mirrors `link` on the wire (JAR bug)

DEFAULT_DATALENGTH = 16  # SysexMSG.java ClearSysexMSG(): sysexdatalength[0] = 16 (never sent)


class SysexMsg(Record):
    TYPE = 6

    def data_byte(self, n: int) -> int:
        return self.values[DATA_OFF + n]

    def set_data_byte(self, n: int, v: int) -> None:
        if 0 <= n < DATA_LEN:
            self.values[DATA_OFF + n] = v & 0xFF

    @property
    def data(self) -> list[int]:
        return list(self.values[DATA_OFF: DATA_OFF + DATA_LEN])

    @data.setter
    def data(self, byte_values: list[int]) -> None:
        if len(byte_values) != DATA_LEN:
            raise ValueError(f"expected {DATA_LEN} bytes, got {len(byte_values)}")
        self.values[DATA_OFF: DATA_OFF + DATA_LEN] = [v & 0xFF for v in byte_values]

    @property
    def name(self) -> str:
        return read_ascii(self.values, NAME_OFF, NAME_LEN)

    @name.setter
    def name(self, text: str) -> None:
        write_ascii(self.values, NAME_OFF, NAME_LEN, text)

    @property
    def link(self) -> int:
        """Chains to another SysexMsg record (0 = no link, 1-140 = 1-based message index).
        The original reads this slot and then overwrites it with the duplicate slot; the two only
        differ in data neither editor would write -- see docs/JAR_DIVERGENCES.md."""
        return self.values[LINK_OFF]

    @link.setter
    def link(self, msg_num: int) -> None:
        if 0 <= msg_num <= 140:
            self.values[LINK_OFF] = msg_num
            self.values[LINK_DUP_OFF] = msg_num  # keep the JAR's on-wire duplication intact

    @property
    def datalength(self) -> int:
        """Editor-local convenience only -- the wire has no real datalength slot (see
        docs/JAR_DIVERGENCES.md), so this always reads back DEFAULT_DATALENGTH."""
        return DEFAULT_DATALENGTH
