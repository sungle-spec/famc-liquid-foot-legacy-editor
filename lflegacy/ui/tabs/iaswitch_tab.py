"""IA SWITCHES tab. IA switches have no name field on the wire -- see
docs/JAR_DIVERGENCES.md -- so the header shows only the switch number."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QGroupBox, QLabel, QSpinBox, QVBoxLayout

from ...model.constants import SYNC_DEVICE_EFFECTS, SYNC_DEVICE_NAMES
from ...model.iaswitch import IA_TYPE_MOMENTARY, IA_TYPE_STEP_THRU, IA_TYPE_STOMP
from ..components import RecordHeader, section
from ..midi_grid import MidiGrid
from .base import RecordTab

_SWITCH_TYPE_NAMES = {IA_TYPE_STOMP: "Stomp", IA_TYPE_MOMENTARY: "Momentary", IA_TYPE_STEP_THRU: "Step-Thru"}


class IASwitchTab(RecordTab):
    RECORD_TYPE = 3

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("IA Switch", has_name=False)
        self.header.record_changed.connect(self.goto)
        lay.addWidget(self.header)

        opts = QGroupBox("Options")
        opts.setObjectName("section")
        og = QGridLayout(opts)
        og.addWidget(QLabel("Switch Type"), 0, 0)
        self.switch_type = QComboBox()
        self.switch_type.addItems([_SWITCH_TYPE_NAMES.get(i, f"Type {i}") for i in range(5)])
        self.switch_type.currentIndexChanged.connect(self._on_switch_type)
        og.addWidget(self.switch_type, 0, 1)

        og.addWidget(QLabel("Sync Device"), 0, 2)
        self.sync_device = QComboBox()
        self.sync_device.addItems([SYNC_DEVICE_NAMES[i] for i in sorted(SYNC_DEVICE_NAMES)])
        self.sync_device.currentIndexChanged.connect(self._on_sync_device)
        og.addWidget(self.sync_device, 0, 3)

        og.addWidget(QLabel("Sync Effect 1"), 1, 0)
        self.sync_effect1 = QComboBox()
        self.sync_effect1.currentIndexChanged.connect(lambda i: self._on_effect(1, i))
        og.addWidget(self.sync_effect1, 1, 1)
        og.addWidget(QLabel("Sync Effect 2"), 1, 2)
        self.sync_effect2 = QComboBox()
        self.sync_effect2.currentIndexChanged.connect(lambda i: self._on_effect(2, i))
        og.addWidget(self.sync_effect2, 1, 3)

        og.addWidget(QLabel("Group (0-15)"), 2, 0)
        self.group = QSpinBox()
        self.group.setRange(0, 15)
        self.group.valueChanged.connect(self._on_group)
        og.addWidget(self.group, 2, 1)
        self.is_global = QCheckBox("Global (ignores preset state)")
        self.is_global.toggled.connect(self._on_global)
        og.addWidget(self.is_global, 2, 2, 1, 2)

        og.addWidget(QLabel("Clone of (0=none, 1-64)"), 3, 0)
        self.clone_of = QSpinBox()
        self.clone_of.setRange(0, 64)
        self.clone_of.valueChanged.connect(self._on_clone)
        og.addWidget(self.clone_of, 3, 1)
        lay.addWidget(opts)

        self.midi_on = MidiGrid()
        self.midi_on.edited.connect(self.dirty)
        lay.addWidget(section("ON Messages (20)", self.midi_on))

        self.midi_off = MidiGrid()
        self.midi_off.edited.connect(self.dirty)
        lay.addWidget(section("OFF/BYPASS Messages (20)", self.midi_off))

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        ia = self.current_record()
        if ia is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.switch_type.setCurrentIndex(ia.switch_type if ia.switch_type < 5 else 0)
        self.sync_device.setCurrentIndex(ia.sync_device if ia.sync_device in SYNC_DEVICE_NAMES else 0)
        self._refresh_effect_lists(ia)
        self.group.setValue(ia.group)
        self.is_global.setChecked(ia.is_global)
        self.clone_of.setValue(ia.clone_of)
        self.midi_on.bind(ia.midi_on_messages)
        self.midi_off.bind(ia.midi_off_messages)
        self._loading = False

    def _refresh_effect_lists(self, ia) -> None:
        effects = SYNC_DEVICE_EFFECTS.get(ia.sync_device, ["NO EFFECT"])
        for combo, current in ((self.sync_effect1, ia.sync_effect_id1), (self.sync_effect2, ia.sync_effect_id2)):
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(effects)
            combo.setCurrentIndex(current if current < len(effects) else 0)
            combo.blockSignals(False)

    def _on_switch_type(self, idx: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.switch_type = idx
            self.dirty.emit()

    def _on_sync_device(self, idx: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.sync_device = idx
            r.sync_effect_id1 = 0
            r.sync_effect_id2 = 0
            self._refresh_effect_lists(r)
            self.dirty.emit()

    def _on_effect(self, which: int, idx: int) -> None:
        if self._loading or idx < 0:
            return
        r = self.current_record()
        if r:
            if which == 1:
                r.sync_effect_id1 = idx
            else:
                r.sync_effect_id2 = idx
            self.dirty.emit()

    def _on_group(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.group = v
            self.dirty.emit()

    def _on_global(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.is_global = v
            self.dirty.emit()

    def _on_clone(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.clone_of = v
            self.dirty.emit()
