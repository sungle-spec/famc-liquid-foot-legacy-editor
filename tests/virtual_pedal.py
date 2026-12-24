"""Puts a SimulatedPedal behind real operating-system virtual MIDI ports, so tests exercise the
same mido/rtmidi path as a real interface. Works on macOS and on Linux with ALSA; Windows has no
virtual ports."""
from __future__ import annotations

import os
import time

import rtmidi

from .simulated_pedal import SimulatedPedal


class VirtualPedal:
    def __init__(self, pedal: SimulatedPedal, latency: float = 0.0):
        self.pedal, self.latency = pedal, latency
        tag = f"lfsim-{os.getpid()}-{id(self) & 0xFFFF:x}"
        self._in, self._out = rtmidi.MidiIn(), rtmidi.MidiOut()
        self._in.ignore_types(sysex=False, timing=True, active_sense=True)
        self._in.open_virtual_port(tag + "-in")
        self._out.open_virtual_port(tag + "-out")
        self._in.set_callback(self._received)
        time.sleep(0.1)  # let the OS announce the new ports
        import mido

        self.out_name = next(n for n in mido.get_output_names() if tag in n)
        self.in_name = next(n for n in mido.get_input_names() if tag in n)

    def _received(self, event, _data=None) -> None:
        for reply in self.pedal.handle(bytes(event[0])):
            if self.latency:
                time.sleep(self.latency)
            self._out.send_message(reply)

    def close(self) -> None:
        self._in.cancel_callback()
        self._in.close_port()
        self._out.close_port()
        self._in.delete()
        self._out.delete()
