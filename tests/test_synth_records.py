"""IASwitch, Config, and SysexMsg records don't appear in the one real dump we have (it
predates those sections being saved). These tests exercise our own encoder/decoder for
those three types in isolation, pinning golden fixtures so a future accidental layout
change is caught even without hardware to compare against. See
docs/LEGACY_PROTOCOL.md#contributing-real-world-data.
"""
from __future__ import annotations

import pathlib

from lflegacy.codec.frame import Frame, TYPE_LAYOUT

SYNTH_DIR = pathlib.Path(__file__).resolve().parent / "fixtures" / "synth"


def _golden_path(type_: int) -> pathlib.Path:
    return SYNTH_DIR / f"type{type_}.hex"


def _make_values(type_: int) -> list[int]:
    layout = TYPE_LAYOUT[type_]
    nv = (layout.wire_sizes[0] - layout.data_off - 5) // 2
    # Deterministic, non-trivial payload: ramps through the full byte range and back.
    return [(i * 37 + type_) & 0xFF for i in range(nv)]


def _ensure_golden(type_: int, raw: bytes) -> bytes:
    """Load the pinned golden hex if present; otherwise create it from `raw` (first run)."""
    path = _golden_path(type_)
    if path.exists():
        return bytes.fromhex(path.read_text().strip())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw.hex())
    return raw


def test_iaswitch_synth_round_trips_and_matches_golden():
    values = _make_values(3)
    f = Frame.new(3, rec_num=5, values=values)
    raw = f.to_bytes()
    assert len(raw) == 277
    golden = _ensure_golden(3, raw)
    assert raw == golden
    reparsed = Frame.parse(raw)
    assert reparsed.type == 3
    assert reparsed.rec_num == 5
    assert reparsed.values == values
    assert reparsed.checksum_ok is True


def test_config_synth_round_trips_and_matches_golden():
    values = _make_values(4)
    f = Frame.new(4, rec_num=0, values=values)
    raw = f.to_bytes()
    assert len(raw) == 524
    golden = _ensure_golden(4, raw)
    assert raw == golden
    reparsed = Frame.parse(raw)
    assert reparsed.type == 4
    assert reparsed.rec_num == 0
    assert reparsed.values == values
    assert reparsed.checksum_ok is True


def test_sysexmsg_synth_round_trips_and_matches_golden():
    values = _make_values(6)
    f = Frame.new(6, rec_num=139, values=values)
    raw = f.to_bytes()
    assert len(raw) == 84
    golden = _ensure_golden(6, raw)
    assert raw == golden
    reparsed = Frame.parse(raw)
    assert reparsed.type == 6
    assert reparsed.rec_num == 139
    assert reparsed.values == values
    assert reparsed.checksum_ok is True
