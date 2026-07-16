"""SET LISTS tab: 20 song slots as "N - name" comboboxes in two columns of 10, matching the
original's "Song 1..Song 20" layout."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QGridLayout, QGroupBox, QLabel, QVBoxLayout

from ...model import wrap
from ...model.setlist import SONG_SLOT_COUNT
from ...model.song import SONG_COUNT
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
        sg.addWidget(QLabel("Song Name"), 0, 0, 1, 2)
        sg.addWidget(QLabel("Song Name"), 0, 2, 1, 2)
        self.slot_boxes: list[QComboBox] = []
        for i in range(SONG_SLOT_COUNT):
            col_pair = 0 if i < 10 else 2
            row = (i % 10) + 1
            sg.addWidget(QLabel(f"Song {i + 1}"), row, col_pair)
            box = QComboBox()
            box.currentIndexChanged.connect(lambda v, idx=i: self._on_slot(idx, v))
            self.slot_boxes.append(box)
            sg.addWidget(box, row, col_pair + 1)
        lay.addWidget(slots)
        lay.addStretch(1)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _song_choices(self) -> list[str]:
        names_by_num: dict[int, str] = {}
        if self._dump is not None:
            for f in self._dump.by_type(2):
                names_by_num[f.rec_num] = wrap(f).name.strip()
        items = ["0 - (none)"]
        for n in range(SONG_COUNT):
            name = names_by_num.get(n, "").strip() or "(empty)"
            items.append(f"{n + 1} - {name}")
        return items

    def _load_index(self, idx: int) -> None:
        setlist = self.current_record()
        if setlist is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: setlist.name, self._set_name)
        choices = self._song_choices()
        for i, box in enumerate(self.slot_boxes):
            box.blockSignals(True)
            box.clear()
            box.addItems(choices)
            box.setCurrentIndex(min(setlist.song_slot(i), len(choices) - 1))
            box.blockSignals(False)
        self._loading = False

    def _set_name(self, text: str) -> None:
        setlist = self.current_record()
        if setlist is not None:
            setlist.name = text

    def _on_slot(self, idx: int, v: int) -> None:
        if self._loading or v < 0:
            return
        r = self.current_record()
        if r:
            r.set_song_slot(idx, v)
            self.dirty.emit()
