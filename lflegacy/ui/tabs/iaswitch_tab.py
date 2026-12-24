"""IA SWITCHES tab. The pedal stores no name for an IA switch (docs/JAR_DIVERGENCES.md), so the
name shown here is kept on this computer (ui/ia_names.py), as in the original editor. One MIDI
table is shared between the ON and OFF banks via a banner button, and a 64-button "Switch Group
Indicator Dash" highlights switches sharing the current record's group (click to jump)."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...model import wrap
from ...model.constants import IA_SWITCH_TYPES, SYNC_DEVICE_EFFECTS, SYNC_DEVICE_NAMES
from ..components import RecordHeader, section
from ..ia_names import MAX_LENGTH, IANames
from ..midi_grid import MidiGrid
from .base import RecordTab

_SWITCH_COUNT = 64


class GroupIndicatorDash(QGroupBox):
    """64 small read-only buttons (S1..S64) highlighting IA switches sharing the current
    record's group; click one to jump to it."""

    def __init__(self):
        super().__init__("Switch Group Indicator Dash")
        self.setObjectName("section")
        grid = QGridLayout(self)
        grid.setSpacing(2)
        self._buttons: list[QPushButton] = []
        for n in range(_SWITCH_COUNT):
            b = QPushButton(f"S{n + 1}")
            b.setFixedSize(40, 24)
            b.clicked.connect(lambda _c, i=n: self.jump(i))
            self._buttons.append(b)
            grid.addWidget(b, n // 8, n % 8)
        self.jump = lambda _i: None  # replaced by the owning tab

    def set_names(self, names: IANames) -> None:
        for n, b in enumerate(self._buttons):
            b.setToolTip(names.get(n))

    def bind(self, groups: list[int], current_group: int) -> None:
        for n, b in enumerate(self._buttons):
            # Group 0 means "no group", so it never lights anything up.
            match = current_group != 0 and groups[n] == current_group
            b.setStyleSheet(
                "background: #5dd84f; color: #0c1a0c; font-weight: 700;" if match else ""
            )


class IASwitchTab(RecordTab):
    RECORD_TYPE = 3

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)

        self.names: IANames | None = None  # supplied by MainWindow
        self.header = RecordHeader("IA Switch", has_name=True)
        self.header.name.setMaxLength(MAX_LENGTH)
        self.header.name.setPlaceholderText("Name this switch")
        self.header.name.setToolTip(
            "Kept on this computer, not in the file: the Liquid-Foot has nowhere to store it"
        )
        self.header.record_changed.connect(self.goto)
        lay.addWidget(self.header)

        self.status_label = QLabel()
        self.status_label.setObjectName("sectionNote")
        lay.addWidget(self.status_label)

        opts = QGroupBox("Options")
        opts.setObjectName("section")
        og = QGridLayout(opts)
        og.addWidget(QLabel("Type"), 0, 0)
        self.switch_type = QComboBox()
        self.switch_type.addItems(IA_SWITCH_TYPES)
        self.switch_type.setToolTip("Defines the behaviour of this IA Switch")
        self.switch_type.currentIndexChanged.connect(self._on_switch_type)
        og.addWidget(self.switch_type, 0, 1)

        og.addWidget(QLabel("Sync Device"), 0, 2)
        self.sync_device = QComboBox()
        self.sync_device.addItems([SYNC_DEVICE_NAMES[i] for i in sorted(SYNC_DEVICE_NAMES)])
        self.sync_device.currentIndexChanged.connect(self._on_sync_device)
        og.addWidget(self.sync_device, 0, 3)

        og.addWidget(QLabel("IA Clone"), 1, 0)
        self.clone_of = QSpinBox()
        self.clone_of.setRange(0, 64)
        self.clone_of.setSpecialValueText("OFF")
        self.clone_of.setToolTip("0=OFF, 1-64 for IA Switch # to Clone")
        self.clone_of.valueChanged.connect(self._on_clone)
        og.addWidget(self.clone_of, 1, 1)

        og.addWidget(QLabel("Group"), 1, 2)
        self.group = QSpinBox()
        self.group.setRange(0, 15)
        self.group.setToolTip("DEFAULT=0 (no group), otherwise assign it a group #")
        self.group.valueChanged.connect(self._on_group)
        og.addWidget(self.group, 1, 3)

        og.addWidget(QLabel("Device Effect ID 1"), 2, 0)
        self.sync_effect1 = QComboBox()
        self.sync_effect1.currentIndexChanged.connect(lambda i: self._on_effect(1, i))
        og.addWidget(self.sync_effect1, 2, 1)
        og.addWidget(QLabel("Device Effect ID 2"), 2, 2)
        self.sync_effect2 = QComboBox()
        self.sync_effect2.currentIndexChanged.connect(lambda i: self._on_effect(2, i))
        og.addWidget(self.sync_effect2, 2, 3)

        self.is_global = QCheckBox("Global")
        self.is_global.setToolTip("Keeps its state between presets instead of taking the preset's initial state")
        self.is_global.toggled.connect(self._on_global)
        og.addWidget(self.is_global, 3, 0, 1, 2)
        lay.addWidget(opts)

        self.midi = MidiGrid()
        self.midi.edited.connect(self.dirty)
        self._bank = 1  # 0 = OFF messages, 1 = ON messages (editor v1.10 opens on ON)
        self.bank_btn = QPushButton()
        self.bank_btn.setObjectName("xfer")
        self.bank_btn.clicked.connect(self._toggle_bank)
        bank_row = QHBoxLayout()
        bank_row.addWidget(self.bank_btn, 1)
        midi_box = QVBoxLayout()
        midi_box.addLayout(bank_row)
        midi_box.addWidget(self.midi)
        midi_wrap = QWidget()
        midi_wrap.setLayout(midi_box)
        lay.addWidget(section("MIDI Messages (20)", midi_wrap))

        self.dash = GroupIndicatorDash()
        self.dash.jump = self.goto
        lay.addWidget(self.dash)

        self._loading = False
        self._set_bank_label()

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _set_bank_label(self) -> None:
        if self._bank == 0:
            self.bank_btn.setText("MIDI OFF MESSAGES  (PRESS for MIDI ON Messages)")
        else:
            self.bank_btn.setText("MIDI ON MESSAGES  (PRESS for MIDI OFF Messages)")

    def _toggle_bank(self) -> None:
        self._bank = 1 - self._bank
        self._set_bank_label()
        r = self.current_record()
        if r is not None:
            self.midi.bind(r.midi_on_messages if self._bank else r.midi_off_messages)

    def _status_text(self, ia) -> str:
        if ia.clone_of:
            n = ia.clone_of - 1
            other = self.names.label(n) if self.names and n < _SWITCH_COUNT else f"IA #{n + 1}"
            return f"Clone of {other}"
        return "Names are kept on this computer. The Liquid-Foot itself only knows switch numbers."

    def set_names(self, names: IANames) -> None:
        self.names = names
        names.changed.connect(self._on_names_changed)
        self._on_names_changed()

    def _on_names_changed(self) -> None:
        self.dash.set_names(self.names)
        ia = self.current_record()
        if ia is not None:
            self.status_label.setText(self._status_text(ia))

    def _rename(self, text: str) -> None:
        try:
            self.names.set(self.current_frame().rec_num, text)
        except OSError as e:
            QMessageBox.warning(self, "Name not saved", f"The name will be lost when you quit.\n\n{e}")

    def _load_index(self, idx: int) -> None:
        ia = self.current_record()
        if ia is None:
            return
        self._loading = True
        self.header.set_index(idx)
        if self.names is not None:
            self.header.bind_name(lambda: self.names.get(ia.rec_num), self._rename)
        self.status_label.setText(self._status_text(ia))
        self.switch_type.setCurrentIndex(ia.switch_type if ia.switch_type < 5 else 0)
        self.sync_device.setCurrentIndex(ia.sync_device if ia.sync_device in SYNC_DEVICE_NAMES else 0)
        self._refresh_effect_lists(ia)
        self.group.setValue(ia.group)
        self.is_global.setChecked(ia.is_global)
        self.clone_of.setValue(ia.clone_of)
        self.midi.bind(ia.midi_on_messages if self._bank else ia.midi_off_messages)
        self._refresh_dash()
        self._loading = False

    def _refresh_dash(self) -> None:
        current = self.current_record()
        if current is None or self._frames is None:
            return
        groups = [None] * _SWITCH_COUNT
        for f in self._frames:
            if 0 <= f.rec_num < _SWITCH_COUNT:
                groups[f.rec_num] = wrap(f).group
        self.dash.bind(groups, current.group)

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
            self._refresh_dash()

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
            self.status_label.setText(self._status_text(r))
            self.dirty.emit()
