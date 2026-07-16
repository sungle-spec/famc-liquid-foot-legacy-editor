"""
MIDI port discovery. The Liquid Foot Pro/Junior only ever spoke MIDI (DIN, or a USB-MIDI
interface feeding DIN) -- there is no USB-serial path on this device family.

mido is imported lazily so the editor runs without it (e.g. for pure codec/model work).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PortInfo:
    kind: str  # "midi-in" | "midi-out"
    name: str  # port name to open
    label: str  # human label for the UI


def find_midi_ports() -> tuple[list[PortInfo], list[PortInfo]]:
    """(inputs, outputs) MIDI ports via mido. Returns ([], []) if mido is missing."""
    try:
        import mido

        ins = [PortInfo("midi-in", n, n) for n in mido.get_input_names()]
        outs = [PortInfo("midi-out", n, n) for n in mido.get_output_names()]
        return ins, outs
    except Exception:
        return [], []


def discover() -> dict[str, list[PortInfo]]:
    """All reachable MIDI ports, grouped. UI calls this to populate the Connect dialog."""
    midi_in, midi_out = find_midi_ports()
    return {"midi_in": midi_in, "midi_out": midi_out}
