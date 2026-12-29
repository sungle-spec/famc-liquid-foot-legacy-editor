"""Anchor invariant: the one real device backup we have must round-trip byte-exact,
forever. This is the single highest-confidence test in the whole project."""
from __future__ import annotations

from lflegacy.codec.dump import Dump, UnknownFrame
from lflegacy.codec.frame import Frame

from .conftest import requires_real_dump


@requires_real_dump
def test_real_dump_loads_with_expected_counts(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    assert not any(isinstance(f, UnknownFrame) for f in dump.frames)
    counts = dump.counts()
    assert counts == {1: 252, 2: 100, 5: 20}
    assert len(dump.frames) == 372


@requires_real_dump
def test_real_dump_round_trips_byte_exact(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    assert dump.to_bytes() == real_dump_bytes


@requires_real_dump
def test_every_frame_individually_round_trips(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    for f in dump.frames:
        assert isinstance(f, Frame)
        assert f.to_bytes() == f.raw
        assert f.checksum_ok is True


@requires_real_dump
def test_editing_one_preset_only_changes_that_frame(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    preset0 = dump.get(1, 0)
    assert preset0 is not None
    original_bytes = [f.to_bytes() for f in dump.frames]

    preset0.values[0] = ord("Z")
    new_bytes = dump.to_bytes()

    # Reconstruct expected output: every frame the same except the edited one.
    rebuilt = b"".join(f.to_bytes() for f in dump.frames)
    assert new_bytes == rebuilt
    changed = [i for i, (a, b) in enumerate(zip(original_bytes, [f.to_bytes() for f in dump.frames])) if a != b]
    assert changed == [dump.frames.index(preset0)]


def test_save_replaces_atomically(tmp_path):
    from lflegacy.codec.frame import Frame

    dump = Dump(frames=[Frame.new(5, 0, [0] * 37)])
    out = tmp_path / "rig.syx"
    dump.save(out)
    assert out.read_bytes() == dump.to_bytes()
    assert not (tmp_path / "rig.syx.tmp").exists()


@requires_real_dump
def test_save_then_load_is_byte_exact(tmp_path, real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    out_path = tmp_path / "roundtrip.syx"
    dump.save(out_path)
    assert out_path.read_bytes() == real_dump_bytes
    reloaded = Dump.load(out_path)
    assert reloaded.to_bytes() == real_dump_bytes
