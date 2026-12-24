"""The four expression-pedal rows shared by PRESETS (over-ride, with min/max) and GLOBAL
(setup, with pedal type)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QGroupBox, QLabel, QSpinBox

from ..model.constants import EXPRESSION_CMD_NAMES, EXPRESSION_MODES
from .midi_grid import channel_labels

PEDALS = 4


class ExpressionPanel(QGroupBox):
    changed = Signal()

    def __init__(self, title: str, *, limits: bool = False, types: bool = False):
        super().__init__(title)
        self.setObjectName("section")
        self._record = None
        self._names = channel_labels([])
        extra = (["Min", "Max"] if limits else []) + (["Type"] if types else [])
        grid = QGridLayout(self)
        for col, head in enumerate(["", "Command", "Midi Chan", "CC #", *extra]):
            grid.addWidget(QLabel(head), 0, col)
        self.rows: list[dict] = []
        for p in range(PEDALS):
            row = {"cmd": QComboBox(), "chan": QComboBox(), "cc": QSpinBox()}
            row["cmd"].addItems(EXPRESSION_CMD_NAMES)
            row["chan"].addItems(self._names)
            if limits:
                row.update(min=QSpinBox(), max=QSpinBox())
            if types:
                row["type"] = QComboBox()
                row["type"].addItems(EXPRESSION_MODES)
            grid.addWidget(QLabel(f"Pedal {p + 1}"), p + 1, 0)
            for col, (field, w) in enumerate(row.items(), start=1):
                if isinstance(w, QSpinBox):
                    w.setRange(0, 127)
                    w.valueChanged.connect(lambda v, i=p, f=field: self._set(i, f, v))
                else:
                    w.currentIndexChanged.connect(lambda v, i=p, f=field: self._set(i, f, v))
                grid.addWidget(w, p + 1, col)
            self.rows.append(row)

    @staticmethod
    def _accessor(field: str) -> str:
        return "exp_type" if field == "type" else f"expression_{field}"

    def bind(self, record) -> None:
        """`record` is a Preset or a Config; both expose the same expression_* accessors."""
        self._record = record
        self._show()

    def set_device_names(self, names: list[str], _offsets=None) -> None:
        self._names = channel_labels(names)
        self._show()

    def _show(self) -> None:
        record, self._record = self._record, None  # suppress _set() while populating
        for p, row in enumerate(self.rows):
            row["chan"].clear()
            row["chan"].addItems(self._names)
            if record is None:
                continue
            for field, w in row.items():
                v = getattr(record, self._accessor(field))(p)
                if isinstance(w, QSpinBox):
                    w.setMaximum(max(127, v))
                    w.setValue(v)
                else:
                    w.setCurrentIndex(v if 0 <= v < w.count() else -1)
            in_use = record.expression_cmd(p) != 0
            for field, w in row.items():
                if field not in ("cmd", "type"):
                    w.setEnabled(in_use)
        self._record = record

    def _set(self, pedal: int, field: str, v: int) -> None:
        r = self._record
        if r is None or v < 0:
            return
        getattr(r, f"set_{self._accessor(field)}")(pedal, v)
        if field == "cmd":
            if v == 0:  # original resets an unused pedal (LiquidFootView.java ~L6777)
                r.set_expression_cc(pedal, 0)
                if "min" in self.rows[pedal]:
                    r.set_expression_min(pedal, 0)
                    r.set_expression_max(pedal, 127)
            self._show()
        self.changed.emit()
