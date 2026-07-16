"""PRESETS tab."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from ...model.preset import BUTTON_GREEN, BUTTON_OFF, BUTTON_RED, EXP_PEDAL_COUNT, Preset
from ..components import RecordHeader, section
from ..midi_grid import MidiGrid
from .base import RecordTab

_BUTTON_COLORS = {BUTTON_OFF: "#3a4046", BUTTON_GREEN: "#5dd84f", BUTTON_RED: "#d8423a"}
_BUTTON_CYCLE = [BUTTON_OFF, BUTTON_GREEN, BUTTON_RED]


class IAStateGrid(QGroupBox):
    """64 small buttons (8x8) cycling Off -> Green -> Red -> Off, one per IA-switch initial
    state (Preset.button_state/set_button_state)."""

    changed = Signal()

    def __init__(self):
        super().__init__("IA Initial States (click to cycle Off/Green/Red)")
        self.setObjectName("section")
        grid = QGridLayout(self)
        grid.setSpacing(2)
        self._buttons: list[QPushButton] = []
        self._preset: Preset | None = None
        for n in range(64):
            b = QPushButton(str(n + 1))
            b.setFixedSize(40, 24)
            b.clicked.connect(lambda _c, i=n: self._cycle(i))
            self._buttons.append(b)
            grid.addWidget(b, n // 8, n % 8)

    def bind(self, preset: Preset) -> None:
        self._preset = preset
        for n, b in enumerate(self._buttons):
            self._paint(n)

    def _paint(self, n: int) -> None:
        state = self._preset.button_state(n)
        self._buttons[n].setStyleSheet(f"background: {_BUTTON_COLORS[state]}; color: white;")

    def _cycle(self, n: int) -> None:
        if self._preset is None:
            return
        cur = self._preset.button_state(n)
        nxt = _BUTTON_CYCLE[(_BUTTON_CYCLE.index(cur) + 1) % 3]
        self._preset.set_button_state(n, nxt)
        self._paint(n)
        self.changed.emit()


class ExpressionPanel(QGroupBox):
    """4 expression-pedal override rows: command, channel, CC, min, max."""

    changed = Signal()

    def __init__(self):
        super().__init__("Expression Pedal Overrides")
        self.setObjectName("section")
        grid = QGridLayout(self)
        for col, h in enumerate(("Pedal", "Chan", "CC #", "Min", "Max")):
            grid.addWidget(QLabel(h), 0, col)
        self._rows: list[dict] = []
        for p in range(EXP_PEDAL_COUNT):
            grid.addWidget(QLabel(f"EXP {p + 1}"), p + 1, 0)
            chan = QSpinBox()
            chan.setRange(0, 16)
            cc = QSpinBox()
            cc.setRange(0, 127)
            mn = QSpinBox()
            mn.setRange(0, 127)
            mx = QSpinBox()
            mx.setRange(0, 127)
            for col, w in enumerate((chan, cc, mn, mx), start=1):
                grid.addWidget(w, p + 1, col)
            self._rows.append({"chan": chan, "cc": cc, "min": mn, "max": mx})
            chan.valueChanged.connect(lambda v, i=p: self._set(i, "chan", v))
            cc.valueChanged.connect(lambda v, i=p: self._set(i, "cc", v))
            mn.valueChanged.connect(lambda v, i=p: self._set(i, "min", v))
            mx.valueChanged.connect(lambda v, i=p: self._set(i, "max", v))
        self._preset: Preset | None = None

    def bind(self, preset: Preset) -> None:
        self._preset = None  # suppress _set() side effects from setValue() below
        for p, row in enumerate(self._rows):
            row["chan"].setValue(preset.expression_chan(p))
            row["cc"].setValue(preset.expression_cc(p))
            row["min"].setValue(preset.expression_min(p))
            row["max"].setValue(preset.expression_max(p))
        self._preset = preset

    def _set(self, pedal: int, field: str, v: int) -> None:
        if self._preset is None:
            return
        if field == "chan":
            self._preset.set_expression_chan(pedal, v)
        elif field == "cc":
            self._preset.set_expression_cc(pedal, v)
        elif field == "min":
            self._preset.set_expression_min(pedal, v)
        elif field == "max":
            self._preset.set_expression_max(pedal, v)
        self.changed.emit()


class PresetsTab(RecordTab):
    RECORD_TYPE = 1

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("Preset", has_name=True)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        opts = QGroupBox("Options")
        opts.setObjectName("section")
        og = QGridLayout(opts)
        og.addWidget(QLabel("Tempo (30-250)"), 0, 0)
        self.tempo = QSpinBox()
        self.tempo.setRange(0, 250)
        self.tempo.valueChanged.connect(self._on_tempo)
        og.addWidget(self.tempo, 0, 1)
        og.addWidget(QLabel("Guitar Tuning"), 0, 2)
        self.tuning = QSpinBox()
        self.tuning.setRange(0, 15)
        self.tuning.valueChanged.connect(self._on_tuning)
        og.addWidget(self.tuning, 0, 3)
        self.switch_on_select = QCheckBox("Switch preset on select")
        self.switch_on_select.toggled.connect(self._on_switch_on_select)
        og.addWidget(self.switch_on_select, 1, 0, 1, 2)
        self.is_ia_type = QCheckBox("Preset acts like an IA switch")
        self.is_ia_type.toggled.connect(self._on_ia_type)
        og.addWidget(self.is_ia_type, 1, 2, 1, 2)
        self.global_override = QCheckBox("Global IA override")
        self.global_override.toggled.connect(self._on_global_override)
        og.addWidget(self.global_override, 2, 0, 1, 2)
        lay.addWidget(opts)

        self.expression = ExpressionPanel()
        self.expression.changed.connect(self.dirty)
        lay.addWidget(self.expression)

        self.midi = MidiGrid()
        self.midi.edited.connect(self.dirty)
        lay.addWidget(section("MIDI Messages (16)", self.midi))

        self.ia_states = IAStateGrid()
        self.ia_states.changed.connect(self.dirty)
        lay.addWidget(self.ia_states)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        preset = self.current_record()
        if preset is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: preset.name, self._set_name)
        self.tempo.setValue(preset.tempo)
        self.tuning.setValue(preset.guitar_tuning)
        self.switch_on_select.setChecked(preset.switch_preset_on_select)
        self.is_ia_type.setChecked(preset.preset_type_is_ia_switch)
        self.global_override.setChecked(preset.global_ia_override)
        self.expression.bind(preset)
        self.midi.bind(preset.midi_messages)
        self.ia_states.bind(preset)
        self._loading = False

    def _set_name(self, text: str) -> None:
        preset = self.current_record()
        if preset is not None:
            preset.name = text

    def _on_tempo(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.tempo = v
            self.dirty.emit()

    def _on_tuning(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.guitar_tuning = v
            self.dirty.emit()

    def _on_switch_on_select(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.switch_preset_on_select = v
            self.dirty.emit()

    def _on_ia_type(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.preset_type_is_ia_switch = v
            self.dirty.emit()

    def _on_global_override(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.global_ia_override = v
            self.dirty.emit()
