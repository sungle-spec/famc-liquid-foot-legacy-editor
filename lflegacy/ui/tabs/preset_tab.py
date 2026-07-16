"""PRESETS tab, laid out to match the original editor: header, then the 16-message MIDI
table with a HELP button, then Expression Pedal Over-Ride, then IA initial states."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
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

from ...model.constants import EXPRESSION_CMD_NAMES, GUITAR_TUNING_NAMES, PRESET_TYPE_NAMES
from ...model.preset import BUTTON_GREEN, BUTTON_OFF, BUTTON_RED, EXP_PEDAL_COUNT, Preset
from ..components import RecordHeader, section
from ..midi_grid import MidiGrid
from .base import RecordTab

_BUTTON_COLORS = {BUTTON_OFF: "#3a4046", BUTTON_GREEN: "#5dd84f", BUTTON_RED: "#d8423a"}
_BUTTON_CYCLE = [BUTTON_OFF, BUTTON_GREEN, BUTTON_RED]

_HELP_TEXT = (
    "<b>Data 1 &amp; Data 2 meanings</b> (from the original editor's per-row help text):<br><br>"
    "<b>SPECIAL commands</b> (Midi Channel column selects which):<br>"
    "&nbsp;&nbsp;TUNER / STEP: no Data 2 value needed, leave at 0<br>"
    "&nbsp;&nbsp;IA Page Set (2nd): Data 2 = 0 (S1-S16) or 1 (S17-S32)<br>"
    "&nbsp;&nbsp;IA Link: Data 2 = 1-64 for On-message trigger, or 65-93 for IA Switch 1-64 Off messages<br>"
    "&nbsp;&nbsp;IA GRP: Data 2 = leave blank for now<br>"
    "&nbsp;&nbsp;Blast chan 1-16: Data 2 = CC# to send to all MIDI channels with a value of 127<br>"
    "&nbsp;&nbsp;SYSEX BLK: Data 2 = Sysex Table message #<br>"
    "&nbsp;&nbsp;Tap Tempo: Data 2 = BPM (31-250)<br><br>"
    "<b>PC # (Program Change)</b>: Data 1 = program number; Data 2 unused.<br>"
    "<b>CC # / Note On / Note Off / Pressure / Pitch</b>: Data 1 and Data 2 are the usual MIDI values for that message type."
)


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
    """4 expression-pedal override rows: command, channel, CC, min, max -- matching the
    original's "EXPRESSION PEDAL OVER-RIDE" table."""

    changed = Signal()

    def __init__(self):
        super().__init__("Expression Pedal Over-Ride")
        self.setObjectName("section")
        grid = QGridLayout(self)
        for col, h in enumerate(("Pedal", "Command", "Midi Chan", "CC #", "Min", "Max")):
            grid.addWidget(QLabel(h), 0, col)
        self._rows: list[dict] = []
        for p in range(EXP_PEDAL_COUNT):
            grid.addWidget(QLabel(f"EXP {p + 1}"), p + 1, 0)
            cmd = QComboBox()
            cmd.addItems(EXPRESSION_CMD_NAMES)
            chan = QSpinBox()
            chan.setRange(0, 16)
            cc = QSpinBox()
            cc.setRange(0, 127)
            mn = QSpinBox()
            mn.setRange(0, 127)
            mx = QSpinBox()
            mx.setRange(0, 127)
            for col, w in enumerate((cmd, chan, cc, mn, mx), start=1):
                grid.addWidget(w, p + 1, col)
            self._rows.append({"cmd": cmd, "chan": chan, "cc": cc, "min": mn, "max": mx})
            cmd.currentIndexChanged.connect(lambda v, i=p: self._set(i, "cmd", v))
            chan.valueChanged.connect(lambda v, i=p: self._set(i, "chan", v))
            cc.valueChanged.connect(lambda v, i=p: self._set(i, "cc", v))
            mn.valueChanged.connect(lambda v, i=p: self._set(i, "min", v))
            mx.valueChanged.connect(lambda v, i=p: self._set(i, "max", v))
        self._preset: Preset | None = None

    def bind(self, preset: Preset) -> None:
        self._preset = None  # suppress _set() side effects from setValue() below
        for p, row in enumerate(self._rows):
            row["cmd"].setCurrentIndex(preset.expression_cmd(p))
            row["chan"].setValue(preset.expression_chan(p))
            row["cc"].setValue(preset.expression_cc(p))
            row["min"].setValue(preset.expression_min(p))
            row["max"].setValue(preset.expression_max(p))
        self._preset = preset

    def _set(self, pedal: int, field: str, v: int) -> None:
        if self._preset is None:
            return
        if field == "cmd":
            self._preset.set_expression_cmd(pedal, v)
        elif field == "chan":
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

        self.preset_type = QComboBox()
        self.preset_type.addItems(PRESET_TYPE_NAMES)
        self.preset_type.currentIndexChanged.connect(self._on_ia_type)

        self.header = RecordHeader("Preset", has_name=True, corner=self.preset_type)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        self.midi = MidiGrid()
        self.midi.edited.connect(self.dirty)
        midi_row = QHBoxLayout()
        midi_row.addStretch(1)
        help_btn = QPushButton("HELP w/ Data 1 & 2")
        help_btn.clicked.connect(self._show_help)
        midi_row.addWidget(help_btn)
        midi_box = QVBoxLayout()
        midi_box.addWidget(self.midi)
        midi_box.addLayout(midi_row)
        midi_wrap = QWidget()
        midi_wrap.setLayout(midi_box)
        lay.addWidget(section("MIDI Messages (16)", midi_wrap))

        self.expression = ExpressionPanel()
        self.expression.changed.connect(self.dirty)
        lay.addWidget(self.expression)

        opts = QGroupBox("Options")
        opts.setObjectName("section")
        og = QGridLayout(opts)
        og.addWidget(QLabel("Tempo (30-250)"), 0, 0)
        self.tempo = QSpinBox()
        self.tempo.setRange(0, 250)
        self.tempo.valueChanged.connect(self._on_tempo)
        og.addWidget(self.tempo, 0, 1)
        og.addWidget(QLabel("Guitar Tuning"), 0, 2)
        self.tuning = QComboBox()
        self.tuning.addItems(
            [*GUITAR_TUNING_NAMES] + [f"Tuning {i}" for i in range(len(GUITAR_TUNING_NAMES), 16)]
        )
        self.tuning.currentIndexChanged.connect(self._on_tuning)
        og.addWidget(self.tuning, 0, 3)
        self.switch_on_select = QCheckBox("Switch Preset on Select")
        self.switch_on_select.toggled.connect(self._on_switch_on_select)
        og.addWidget(self.switch_on_select, 1, 0, 1, 2)
        self.global_override = QCheckBox("Block Global IA")
        self.global_override.toggled.connect(self._on_global_override)
        og.addWidget(self.global_override, 1, 2, 1, 2)
        lay.addWidget(opts)

        self.ia_states = IAStateGrid()
        self.ia_states.changed.connect(self.dirty)
        lay.addWidget(self.ia_states)

        self._loading = False

    def _show_help(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("HELP w/ Data 1 & 2")
        box.setTextFormat(Qt.RichText)
        box.setText(_HELP_TEXT)
        box.exec()

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        preset = self.current_record()
        if preset is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: preset.name, self._set_name)
        self.preset_type.setCurrentIndex(1 if preset.preset_type_is_ia_switch else 0)
        self.tempo.setValue(preset.tempo)
        self.tuning.setCurrentIndex(preset.guitar_tuning)
        self.switch_on_select.setChecked(preset.switch_preset_on_select)
        self.global_override.setChecked(preset.global_ia_override)
        self.expression.bind(preset)
        self.midi.bind(preset.midi_messages)
        self.ia_states.bind(preset)
        self._loading = False

    def _set_name(self, text: str) -> None:
        preset = self.current_record()
        if preset is not None:
            preset.name = text

    def _on_ia_type(self, idx: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.preset_type_is_ia_switch = idx == 1
            self.dirty.emit()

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

    def _on_global_override(self, v: bool) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.global_ia_override = v
            self.dirty.emit()
