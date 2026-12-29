"""Shared themed widgets, adapted from the sibling famc-liquid-foot-usb-editor project's
ui/components.py to this project's simpler record shapes (no "nick" field; IA-switch names
are kept on this computer, not in the record -- see docs/JAR_DIVERGENCES.md). Edits write
straight into a record's typed model wrapper, so re-encoding via Frame.to_bytes() stays
lossless.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .theme import GREEN, RED


def section(title: str, body: QWidget, note: str = "") -> QGroupBox:
    """A titled section panel (the original's bordered, captioned boxes)."""
    box = QGroupBox(title)
    box.setObjectName("section")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(8, 6, 8, 8)
    lay.setSpacing(5)
    if note:
        lab = QLabel(note)
        lab.setObjectName("sectionNote")
        lab.setWordWrap(True)
        lay.addWidget(lab)
    lay.addWidget(body)
    return box


class _BitToggleBase(QPushButton):
    """Bound to one bit (`mask`) of `values[offset]`. Shared paint-agnostic logic for
    ToggleSwitch (pill) and RockerSwitch (vertical hardware-style rocker)."""

    changed = Signal()

    def __init__(self, offset: int, mask: int, invert: bool = False):
        super().__init__()
        self.offset, self.mask, self.invert = offset, mask, invert
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self._values: list[int] | None = None
        self.toggled.connect(self._on_toggle)

    def bind(self, values: list[int]) -> None:
        self._values = values
        on = bool(values[self.offset] & self.mask)
        if self.invert:
            on = not on
        self.blockSignals(True)
        self.setChecked(on)
        self.blockSignals(False)
        self.update()

    def _on_toggle(self, checked: bool) -> None:
        if self._values is None:
            return
        bit_on = (not checked) if self.invert else checked
        cur = self._values[self.offset]
        new = (cur | self.mask) if bit_on else (cur & ~self.mask & 0xFF)
        if new != cur:
            self._values[self.offset] = new
            self.changed.emit()
        self.update()


class ToggleSwitch(_BitToggleBase):
    """A red/green pill toggle."""

    def __init__(self, offset: int, mask: int, invert: bool = False):
        super().__init__(offset, mask, invert)
        self.setFixedSize(34, 20)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        track = QColor(GREEN if on else RED)
        track.setAlpha(80)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 9, 9)
        knob = QColor(GREEN if on else RED)
        x = self.width() - 17 if on else 3
        p.setBrush(knob)
        p.drawEllipse(x, 3, 14, 14)
        p.end()


class RockerSwitch(_BitToggleBase):
    """A vertical red/green rocker switch, matching the device's hardware toggles."""

    def __init__(self, offset: int, mask: int, invert: bool = False):
        super().__init__(offset, mask, invert)
        self.setFixedSize(22, 30)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        body = QColor(GREEN if on else RED)
        edge = QColor(body).darker(160)
        r = self.rect().adjusted(2, 1, -2, -1)
        p.setPen(edge)
        p.setBrush(body)
        p.drawRoundedRect(r, 3, 3)
        hi = QColor(255, 255, 255, 70)
        half = r.adjusted(1, 1, -1, -r.height() // 2)
        if not on:
            half = r.adjusted(1, r.height() // 2, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(hi)
        p.drawRoundedRect(half, 2, 2)
        p.setPen(QColor("white"))
        f = QFont(self.font())
        f.setPointSize(8)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r.adjusted(0, 1, 0, -r.height() // 2), Qt.AlignCenter, "I")
        p.drawText(r.adjusted(0, r.height() // 2, 0, -1), Qt.AlignCenter, "O")
        p.end()


class LabeledToggle(QWidget):
    """A RockerSwitch with a caption to its right."""

    changed = Signal()

    def __init__(self, offset: int, mask: int, label: str, invert: bool = False):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(7)
        self.toggle = RockerSwitch(offset, mask, invert)
        self.toggle.changed.connect(self.changed)
        lay.addWidget(self.toggle, 0, Qt.AlignVCenter)
        cap = QLabel(label)
        cap.setWordWrap(True)
        lay.addWidget(cap, 1)

    def bind(self, values: list[int]) -> None:
        self.toggle.bind(values)


class RecordHeader(QWidget):
    """The per-record header strip, matching the original editor's oversized record-number
    spinner + full-width name "LCD" field, with an optional widget (`corner`) docked to the
    top-right for a per-tab mode dropdown (e.g. Preset's "Normal Preset" selector). Transfer
    buttons move to a slim second row underneath so the top row stays visually dominant, the
    way the original's record picker dominates each tab.

    Emits `record_changed(index)` and `edited()`; the transfer buttons emit `transfer(kind)`
    with kind in {to, from, all_to, all_from}.

    Unlike the LF+ editor this is modeled on, legacy records have no "nick" field, and this
    widget binds against a `(get_name, set_name)` pair rather than a raw byte offset, since
    name offsets differ per record type (and IA-Switches have no name at all -- pass
    has_name=False)."""

    record_changed = Signal(int)
    edited = Signal()
    transfer = Signal(str)

    def __init__(self, title: str, has_name: bool = True, corner: QWidget | None = None):
        super().__init__()
        self.has_name = has_name
        self._get_name = None
        self._set_name = None
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(10)

        ttl = QLabel(title)
        ttl.setObjectName("tabTitle")
        top.addWidget(ttl)

        self.spin = QSpinBox()
        self.spin.setObjectName("recordSpin")
        self.spin.setMinimum(1)
        self.spin.setMaximum(1)
        self.spin.setFixedWidth(96)
        self.spin.setFixedHeight(44)
        self.spin.valueChanged.connect(lambda v: self.record_changed.emit(v - 1))
        top.addWidget(self.spin)

        if has_name:
            self.name = QLineEdit()
            self.name.setObjectName("lcd")
            self.name.setMaxLength(16)
            self.name.setFixedHeight(44)
            self.name.editingFinished.connect(self._write_name)
            top.addWidget(self.name, 1)
        else:
            top.addStretch(1)

        if corner is not None:
            top.addWidget(corner, 0)
        root.addLayout(top)

        xfer_row = QHBoxLayout()
        xfer_row.addStretch(1)
        for kind, text in (
            ("to", "To Device"),
            ("from", "From Device"),
            ("all_to", "All To Device"),
            ("all_from", "All From Device"),
        ):
            b = QPushButton(text)
            b.setObjectName("xfer")
            b.clicked.connect(lambda _c, k=kind: self.transfer.emit(k))
            xfer_row.addWidget(b)
        root.addLayout(xfer_row)

    def set_count(self, n: int) -> None:
        self.spin.blockSignals(True)
        self.spin.setMaximum(max(1, n))
        self.spin.blockSignals(False)

    def set_index(self, idx: int) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(idx + 1)
        self.spin.blockSignals(False)

    def bind_name(self, get_name, set_name) -> None:
        """get_name() -> str, set_name(str) -> None. Call once per record selected."""
        self._get_name, self._set_name = get_name, set_name
        if self.has_name:
            self.name.blockSignals(True)
            self.name.setText(get_name())
            self.name.blockSignals(False)

    def _write_name(self) -> None:
        if self._set_name is None:
            return
        self._set_name(self.name.text())
        self.edited.emit()
