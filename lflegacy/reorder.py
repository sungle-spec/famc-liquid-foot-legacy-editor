"""Preset reordering with reference rewriting.

A preset's "number" is its physical slot (Frame.rec_num, 0-251) and is what Songs reference
in their 12 preset slots. Moving a preset to a new position means physically relocating its
*content* between slots and then rewriting every Song's preset-slot references so they keep
pointing at the same logical preset. This mirrors the original editor's "Re-order with
Save/Sync" feature (see docs/PARITY-equivalent write-up in the sibling project).
"""
from __future__ import annotations

from .codec.dump import Dump
from .model import wrap
from .model.preset import PRESET_COUNT
from .model.song import Song


def move_preset(dump: Dump, src: int, dst: int) -> None:
    """Move the preset at slot `src` to slot `dst`, shifting the presets in between by one
    (list.insert semantics), and rewrite every Song's preset-slot references so each still
    points at the same logical preset by name/content."""
    if not (0 <= src < PRESET_COUNT and 0 <= dst < PRESET_COUNT):
        raise ValueError(f"src/dst must be 0-{PRESET_COUNT - 1}")
    if src == dst:
        return

    presets = {f.rec_num: f for f in dump.by_type(1)}
    order = list(range(PRESET_COUNT))
    order.insert(dst, order.pop(src))
    # order[new_slot] = old_slot the content came from
    old_to_new = {old: new for new, old in enumerate(order)}

    new_values_by_slot: dict[int, list[int]] = {}
    for new_slot, old_slot in enumerate(order):
        frame = presets.get(old_slot)
        if frame is not None:
            new_values_by_slot[new_slot] = list(frame.values)

    for new_slot, values in new_values_by_slot.items():
        frame = presets.get(order[new_slot])
        # Re-home this frame object at its new slot (reuse whichever original Frame object
        # sat at old_slot, so Frame.raw-derived header bytes like dev_id are preserved).
        frame.rec_num = new_slot
        frame.values = values

    _renumber_frames_in_dump(dump, presets, order)

    for song_frame in dump.by_type(2):
        song = wrap(song_frame)
        assert isinstance(song, Song)
        for i in range(12):
            old_num = song.preset_slot(i)
            if old_num in old_to_new:
                song.set_preset_slot(i, old_to_new[old_num])


def _renumber_frames_in_dump(dump: Dump, presets: dict[int, "object"], order: list[int]) -> None:
    """presets maps OLD rec_num -> Frame. `order[new_slot] = old_slot`. Frame.rec_num for
    each preset frame has already been rewritten in `move_preset`; this just re-sorts
    `dump.frames` so on-disk order matches the new slot order (cosmetic, but keeps a saved
    file's preset block in ascending rec_num order like the original editor emits)."""
    by_new_slot = {}
    for new_slot, old_slot in enumerate(order):
        frame = presets.get(old_slot)
        if frame is not None:
            by_new_slot[new_slot] = frame

    non_preset = [f for f in dump.frames if f not in presets.values()]
    ordered_presets = [by_new_slot[n] for n in sorted(by_new_slot)]
    # Presets first (matching SAVE_ORDER's convention of presets leading), then everything else.
    dump.frames = ordered_presets + non_preset
