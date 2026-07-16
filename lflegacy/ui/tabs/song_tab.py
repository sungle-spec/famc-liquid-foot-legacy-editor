"""SONGS tab."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QLabel, QSpinBox, QVBoxLayout

from ...model.song import PRESET_SLOT_COUNT
from ..components import RecordHeader, section
from ..midi_grid import MidiGrid
from .base import RecordTab


class SongsTab(RecordTab):
    RECORD_TYPE = 2

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("Song", has_name=True)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        opts = QGroupBox("Options")
        opts.setObjectName("section")
        og = QGridLayout(opts)
        og.addWidget(QLabel("Tempo (31-250)"), 0, 0)
        self.tempo = QSpinBox()
        self.tempo.setRange(31, 250)
        self.tempo.valueChanged.connect(self._on_tempo)
        og.addWidget(self.tempo, 0, 1)
        self.preset_mode = QCheckBox("Preset mode")
        self.preset_mode.toggled.connect(self._on_preset_mode)
        og.addWidget(self.preset_mode, 1, 0)
        self.tempo_mode = QCheckBox("Tempo mode")
        self.tempo_mode.toggled.connect(self._on_tempo_mode)
        og.addWidget(self.tempo_mode, 1, 1)
        lay.addWidget(opts)

        slots = QGroupBox("Preset Slots (12)")
        slots.setObjectName("section")
        sg = QGridLayout(slots)
        self.slot_boxes: list[QSpinBox] = []
        for i in range(PRESET_SLOT_COUNT):
            sg.addWidget(QLabel(f"Slot {i + 1}"), i // 4, (i % 4) * 2)
            box = QSpinBox()
            box.setRange(0, 252)
            box.valueChanged.connect(lambda v, idx=i: self._on_slot(idx, v))
            self.slot_boxes.append(box)
            sg.addWidget(box, i // 4, (i % 4) * 2 + 1)
        lay.addWidget(slots)

        self.midi = MidiGrid()
        self.midi.edited.connect(self.dirty)
        self.midi_section = section("MIDI Trigger Messages (5)", self.midi)
        lay.addWidget(self.midi_section)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        song = self.current_record()
        if song is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: song.name, self._set_name)
        self.tempo.setValue(song.tempo)
        self.preset_mode.setChecked(song.preset_mode)
        self.tempo_mode.setChecked(song.tempo_mode)
        for i, box in enumerate(self.slot_boxes):
            box.blockSignals(True)
            box.setValue(song.preset_slot(i))
            box.blockSignals(False)
        self.midi_section.setVisible(song.has_extended_fields)
        if song.has_extended_fields:
            self.midi.bind(song.midi_messages)
        self._loading = False

    def _set_name(self, text: str) -> None:
        song = self.current_record()
        if song is not None:
            song.name = text

    def _on_tempo(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.tempo = v
            self.dirty.emit()

    def _on_preset_mode(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.preset_mode = v
            self.dirty.emit()

    def _on_tempo_mode(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.tempo_mode = v
            self.dirty.emit()

    def _on_slot(self, idx: int, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.set_preset_slot(idx, v)
            self.dirty.emit()
