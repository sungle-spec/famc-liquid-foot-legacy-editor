"""Preset reorder engine: relocates content between slots and rewrites Song references."""
from __future__ import annotations

from lflegacy.codec.dump import Dump
from lflegacy.model import wrap
from lflegacy.reorder import move_preset

from .conftest import requires_real_dump


@requires_real_dump
def test_move_preset_relocates_content(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    name_before = wrap(dump.get(1, 0)).name
    assert name_before.strip() == "Clean"

    move_preset(dump, src=0, dst=5)

    # The content that was at slot 0 now lives at slot 5.
    assert wrap(dump.get(1, 5)).name == name_before
    # Slots 0-4 shifted up by one; whatever was at slot 1 is now at slot 0.
    original_slot1_name = None
    for f in Dump.from_bytes(real_dump_bytes).by_type(1):
        if f.rec_num == 1:
            original_slot1_name = wrap(f).name
    assert wrap(dump.get(1, 0)).name == original_slot1_name


@requires_real_dump
def test_move_preset_rewrites_song_references(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    song = wrap(dump.get(2, 0))
    song.set_preset_slot(0, 0)  # song's first preset slot points at preset 0 ("Clean")

    move_preset(dump, src=0, dst=10)

    # The song's slot 0 must now point at wherever "Clean" ended up (slot 10).
    assert song.preset_slot(0) == 10


@requires_real_dump
def test_move_preset_all_252_slots_still_present(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    move_preset(dump, src=100, dst=3)
    rec_nums = sorted(f.rec_num for f in dump.by_type(1))
    assert rec_nums == list(range(252))


@requires_real_dump
def test_move_preset_noop_when_src_equals_dst(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    before = dump.to_bytes()
    move_preset(dump, src=5, dst=5)
    assert dump.to_bytes() == before


def test_move_preset_rejects_out_of_range():
    import pytest

    from lflegacy.codec.frame import Frame

    dump = Dump(frames=[Frame.new(1, i, [0] * 130) for i in range(5)])
    with pytest.raises(ValueError):
        move_preset(dump, src=0, dst=999)
