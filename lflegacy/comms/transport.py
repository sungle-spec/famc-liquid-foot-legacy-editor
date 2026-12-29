"""
Transport abstraction: send/receive raw legacy sysex bytes over MIDI/DIN.

The Liquid Foot Pro/Junior only ever spoke MIDI (no USB), so this module carries only the
MIDI carrier -- ported near-verbatim from the sibling famc-liquid-foot-usb-editor project's
`comms/transport.py`, where it's noted as "the JAR-proven one" (the very JAR that is this
project's protocol spec). Nothing here writes to a device on its own -- the protocol layer
(comms/protocol.py) drives it.
"""
from __future__ import annotations

import time
from typing import Protocol

SYSEX_START = 0xF0
SYSEX_END = 0xF7


class Transport(Protocol):
    def send(self, data: bytes) -> None: ...
    def read_frames(self, idle_timeout: float = 1.0, overall_timeout: float = 10.0) -> list[bytes]: ...
    def read_one_frame(self, overall_timeout: float = 3.0) -> bytes: ...
    def flush_input(self) -> None: ...
    def close(self) -> None: ...


def split_sysex(buf: bytes) -> list[bytes]:
    """Extract complete F0..F7 frames from a byte buffer."""
    frames, i, n = [], 0, len(buf)
    while i < n:
        if buf[i] != SYSEX_START:
            i += 1
            continue
        j = buf.find(SYSEX_END, i + 1)
        if j == -1:
            break
        frames.append(buf[i: j + 1])
        i = j + 1
    return frames


class MidiTransport:
    """MIDI carrier (DIN, or a USB-MIDI interface feeding DIN) -- the device's only
    transport. Needs an output port for requests/writes and an input port for replies."""

    def __init__(self, out_name: str, in_name: str):
        import mido  # lazy

        self._mido = mido
        self.out = mido.open_output(out_name)
        try:
            self.inp = mido.open_input(in_name)
        except Exception:
            try:
                self.out.close()
            except Exception:
                pass
            raise

    def send(self, data: bytes) -> None:
        # One complete message: sysex including F0..F7, or a short message such as Program Change.
        self.out.send(self._mido.Message.from_bytes(data))

    def read_frames(self, idle_timeout: float = 1.0, overall_timeout: float = 10.0) -> list[bytes]:
        frames: list[bytes] = []
        t0 = last = time.time()
        while time.time() - t0 < overall_timeout:
            msg = self.inp.poll()
            if msg is not None and msg.type == "sysex":
                frames.append(bytes([SYSEX_START, *msg.data, SYSEX_END]))
                last = time.time()
            elif frames and time.time() - last > idle_timeout:
                break
            else:
                time.sleep(0.005)
        return frames

    def read_one_frame(self, overall_timeout: float = 3.0) -> bytes:
        """One sysex message, returned the instant it arrives -- no idle wait after (mido
        already delivers whole messages)."""
        t0 = time.time()
        while time.time() - t0 < overall_timeout:
            msg = self.inp.poll()
            if msg is not None and msg.type == "sysex":
                return bytes([SYSEX_START, *msg.data, SYSEX_END])
            time.sleep(0.005)
        return b""

    def flush_input(self) -> None:
        while self.inp.poll() is not None:
            pass

    def close(self) -> None:
        for p in (getattr(self, "out", None), getattr(self, "inp", None)):
            try:
                p and p.close()
            except Exception:
                pass


class MidiOutputTransport:
    """Output-only MIDI carrier. Firmware sending (see firmware.py) is fire-and-forget with
    no reply protocol to parse, so it doesn't need an input port at all -- unlike
    MidiTransport, which read/write device comms requires. `read_*`/`flush_input` are no-ops
    so this still satisfies the Transport protocol shape."""

    def __init__(self, out_name: str):
        import mido  # lazy

        self._mido = mido
        self.out = mido.open_output(out_name)

    def send(self, data: bytes) -> None:
        msg = self._mido.Message("sysex", data=list(data[1:-1]))
        self.out.send(msg)

    def read_frames(self, idle_timeout: float = 1.0, overall_timeout: float = 10.0) -> list[bytes]:
        return []

    def read_one_frame(self, overall_timeout: float = 3.0) -> bytes:
        return b""

    def flush_input(self) -> None:
        pass

    def close(self) -> None:
        try:
            self.out.close()
        except Exception:
            pass
