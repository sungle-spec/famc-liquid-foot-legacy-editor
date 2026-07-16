"""SET LISTS tab."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QGroupBox, QLabel, QSpinBox, QVBoxLayout

from ...model.setlist import SONG_SLOT_COUNT
from ..components import RecordHeader
from .base import RecordTab


class SetlistsTab(RecordTab):
    RECORD_TYPE = 5

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("Set List", has_name=True)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        slots = QGroupBox("Song Slots (20)")
        slots.setObjectName("section")
        sg = QGridLayout(slots)
        self.slot_boxes: list[QSpinBox] = []
        for i in range(SONG_SLOT_COUNT):
            sg.addWidget(QLabel(f"Slot {i + 1}"), i // 5, (i % 5) * 2)
            box = QSpinBox()
            box.setRange(0, 100)
            box.valueChanged.connect(lambda v, idx=i: self._on_slot(idx, v))
            self.slot_boxes.append(box)
            sg.addWidget(box, i // 5, (i % 5) * 2 + 1)
        lay.addWidget(slots)
        lay.addStretch(1)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        setlist = self.current_record()
        if setlist is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: setlist.name, self._set_name)
        for i, box in enumerate(self.slot_boxes):
            box.blockSignals(True)
            box.setValue(setlist.song_slot(i))
            box.blockSignals(False)
        self._loading = False

    def _set_name(self, text: str) -> None:
        setlist = self.current_record()
        if setlist is not None:
            setlist.name = text

    def _on_slot(self, idx: int, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.set_song_slot(idx, v)
            self.dirty.emit()
