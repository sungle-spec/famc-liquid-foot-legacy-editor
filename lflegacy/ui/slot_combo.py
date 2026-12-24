"""A dropdown of "N - name" records for Song preset slots and Set List song slots.

The stored value is the record's 0-based position: 0 is record 1. There is no "none" value; an
unset slot really does point at record 1 (LiquidFootView.java paintSong/paintSetlist select
item `value` from a list whose first entry is "1 - ...")."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox

from ..model import wrap


def record_labels(dump, type_: int, count: int) -> list[str]:
    names = {f.rec_num: wrap(f).name.strip() for f in dump.by_type(type_)} if dump is not None else {}
    return [f"{n + 1} - {names.get(n) or '(empty)'}" for n in range(count)]


def show_slot(box: QComboBox, labels: list[str], stored: int) -> None:
    box.blockSignals(True)
    box.clear()
    box.addItems(labels)
    ok = 0 <= stored < len(labels)
    box.setPlaceholderText("" if ok else f"(invalid: {stored + 1})")
    box.setCurrentIndex(stored if ok else -1)
    box.blockSignals(False)
