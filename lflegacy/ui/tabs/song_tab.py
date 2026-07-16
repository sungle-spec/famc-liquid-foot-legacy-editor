"""SONGS tab, laid out to match the original: header + Preset Mode / Tempo Active, then the
12 preset slots as "N - name" comboboxes in two rows of six (P1-P6 / P7-P12), each showing
the live preset name and P2-P6 offering a "Block" checkbox (Song.pblock)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QSpinBox,
    QVBoxLayout,
)

from ...model import wrap
from ...model.preset import PRESET_COUNT
from ...model.song import PRESET_SLOT_COUNT
from ..components import RecordHeader, section
from ..midi_grid import MidiGrid
from .base import RecordTab

_PRESET_MODE_NAMES = ("6 Button Preset Mode", "12 Button Preset Mode")


class SongsTab(RecordTab):
    RECORD_TYPE = 2

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)

        self.preset_mode = QComboBox()
        self.preset_mode.addItems(_PRESET_MODE_NAMES)
        self.preset_mode.currentIndexChanged.connect(self._on_preset_mode)

        self.header = RecordHeader("Song", has_name=True, corner=self.preset_mode)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        opts = QGridLayout()
        opts.addWidget(QLabel("Tempo (31-250)"), 0, 0)
        self.tempo = QSpinBox()
        self.tempo.setRange(31, 250)
        self.tempo.valueChanged.connect(self._on_tempo)
        opts.addWidget(self.tempo, 0, 1)
        self.tempo_active = QCheckBox("Tempo Active")
        self.tempo_active.toggled.connect(self._on_tempo_mode)
        opts.addWidget(self.tempo_active, 0, 2)
        self.tempo_preset_override = QCheckBox("Tempo Preset Override")
        self.tempo_preset_override.toggled.connect(self._on_tempo_override)
        opts.addWidget(self.tempo_preset_override, 0, 3)
        lay.addLayout(opts)

        slots = QGroupBox("Preset Slots (12)")
        slots.setObjectName("section")
        sg = QGridLayout(slots)
        self.slot_boxes: list[QComboBox] = []
        self.block_boxes: dict[int, QCheckBox] = {}
        for i in range(PRESET_SLOT_COUNT):
            row, col = divmod(i, 6)
            cell = QVBoxLayout()
            cell.addWidget(QLabel(f"P{i + 1}"))
            box = QComboBox()
            box.currentIndexChanged.connect(lambda v, idx=i: self._on_slot(idx, v))
            self.slot_boxes.append(box)
            cell.addWidget(box)
            if 2 <= (i + 1) <= 6:
                blk = QCheckBox("Block")
                blk.toggled.connect(lambda v, n=i + 1: self._on_block(n, v))
                self.block_boxes[i + 1] = blk
                cell.addWidget(blk)
            sg.addLayout(cell, row, col)
        lay.addWidget(slots)

        self.midi = MidiGrid()
        self.midi.edited.connect(self.dirty)
        self.midi_section = section("MIDI Trigger Messages (5)", self.midi)
        lay.addWidget(self.midi_section)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _preset_choices(self) -> list[str]:
        names_by_num: dict[int, str] = {}
        if self._dump is not None:
            for f in self._dump.by_type(1):
                names_by_num[f.rec_num] = wrap(f).name.strip()
        items = ["0 - (none)"]
        for n in range(PRESET_COUNT):
            name = names_by_num.get(n, "").strip() or "(empty)"
            items.append(f"{n + 1} - {name}")
        return items

    def _load_index(self, idx: int) -> None:
        song = self.current_record()
        if song is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: song.name, self._set_name)
        self.preset_mode.setCurrentIndex(1 if song.preset_mode else 0)
        self.tempo.setValue(song.tempo)
        self.tempo_active.setChecked(song.tempo_mode)
        self.tempo_preset_override.setChecked(song.preset_tempo_override)
        choices = self._preset_choices()
        for i, box in enumerate(self.slot_boxes):
            box.blockSignals(True)
            box.clear()
            box.addItems(choices)
            box.setCurrentIndex(min(song.preset_slot(i), len(choices) - 1))
            box.blockSignals(False)
        for n, blk in self.block_boxes.items():
            blk.blockSignals(True)
            blk.setChecked(song.pblock(n))
            blk.blockSignals(False)
        self.midi_section.setVisible(song.has_extended_fields)
        self.tempo_preset_override.setEnabled(song.has_extended_fields)
        if song.has_extended_fields:
            self.midi.bind(song.midi_messages)
        self._loading = False

    def _set_name(self, text: str) -> None:
        song = self.current_record()
        if song is not None:
            song.name = text

    def _on_preset_mode(self, idx: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.preset_mode = idx == 1
            self.dirty.emit()

    def _on_tempo(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.tempo = v
            self.dirty.emit()

    def _on_tempo_mode(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.tempo_mode = v
            self.dirty.emit()

    def _on_tempo_override(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.preset_tempo_override = v
            self.dirty.emit()

    def _on_slot(self, idx: int, v: int) -> None:
        if self._loading or v < 0:
            return
        r = self.current_record()
        if r:
            r.set_preset_slot(idx, v)
            self.dirty.emit()

    def _on_block(self, n: int, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.set_pblock(n, v)
            self.dirty.emit()
