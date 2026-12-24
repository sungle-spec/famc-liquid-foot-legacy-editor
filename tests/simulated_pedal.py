"""A simulated Liquid Foot Pro/Junior, driven one MIDI message at a time.

It is built from the original editor's expectations, not from a real unit, so it can show that
two editors behave alike and that ours copes with trouble. It can't show how real firmware
behaves."""
from __future__ import annotations

from dataclasses import dataclass, field

from lflegacy.codec.frame import TYPE_LAYOUT, ChecksumError, Frame, FrameError, nibbles_to_int
from lflegacy.comms.protocol import OP_CONNECTION_TEST, REPLY_TYPE_FOR_OP


@dataclass
class SimulatedPedal:
    records: dict[tuple[int, int], Frame] = field(default_factory=dict)
    version: tuple[int, int] = (1, 90)
    junior: bool = False
    received: list[bytes] = field(default_factory=list)
    rejected: int = 0  # writes dropped for a bad checksum or shape
    current_preset: int | None = None
    _bank: int = 0
    # Trouble to cause: each names the requests (counted from 0) it affects.
    ignore: set[int] = field(default_factory=set)
    corrupt: set[int] = field(default_factory=set)
    misnumber: set[int] = field(default_factory=set)
    echo: bool = False  # interface loops our own bytes back
    _requests: int = 0

    @classmethod
    def filled(cls, seed: int = 1, **kw) -> "SimulatedPedal":
        """Every record present, with recognisable, valid contents."""
        from lflegacy.model import wrap
        from lflegacy.model.blank import blank_values

        pedal = cls(**kw)
        for t, layout in TYPE_LAYOUT.items():
            for n in range(layout.count):
                values = blank_values(t) if t != 4 else [seed] * 233 + [0] * 22
                frame = Frame.new(t, n, values)
                if t == 4:
                    frame.values[30] = 0x7F  # sysex ID
                    frame.values[162] = 6
                    for i in range(6, 14, 2):
                        frame.values[i] = 0x80 | seed  # a pedal command the original accepts
                elif t == 3:
                    wrap(frame).group = n % 16
                else:
                    wrap(frame).name = f"T{t} #{n + 1}"
                pedal.records[(t, n)] = frame
        return pedal

    def handle(self, msg: bytes) -> list[bytes]:
        """What the pedal sends back, if anything."""
        if msg[0] == 0xF0:  # F7 ends the message; stray bytes after it mean nothing on the wire
            msg = msg[: msg.index(0xF7) + 1]
        self.received.append(bytes(msg))
        out = [bytes(msg)] if self.echo else []
        if msg[0] & 0xF0 == 0xB0 and msg[1] == 0:
            self._bank = msg[2]
        elif msg[0] & 0xF0 == 0xC0:
            self.current_preset = self._bank * 128 + msg[1]
        elif msg[0] == 0xF0 and len(msg) == 12 and msg[6] == 2:
            out += self._answer(msg[5], nibbles_to_int(msg[7:11]))
        elif msg[0] == 0xF0:
            try:
                frame = Frame.parse(bytes(msg), strict=True)
                self.records[(frame.type, frame.rec_num)] = frame
            except (ChecksumError, FrameError):
                self.rejected += 1
        return out

    def _answer(self, op: int, n: int) -> list[bytes]:
        turn, self._requests = self._requests, self._requests + 1
        if turn in self.ignore:
            return []
        if op == OP_CONNECTION_TEST:
            flags = [1, 0, 1, 5 if self.junior else 0]
            return [bytes([0xF0, 0, 0, 0x7F, *self.version, *flags, *[0] * 6, 0xF7])]
        frame = self.records.get((REPLY_TYPE_FOR_OP.get(op, 0), n))
        if frame is None:
            return []
        if turn in self.misnumber:
            frame = Frame.new(frame.type, n + 1, list(frame.values))
        wire = bytearray(frame.to_bytes())
        if turn in self.corrupt:
            wire[20] ^= 0x01
        return [bytes(wire)]
