"""A themed table for editing a list of 3-byte MIDI message cells (model.midi.MidiCell).
Used by Presets/Songs/IA-Switches for their MIDI command lists."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHeaderView, QSpinBox, QTableWidget, QTableWidgetItem

from ..model.midi import CMD_NAMES, MidiCell

COLUMNS = ("#", "Command", "Channel", "Data 1", "Data 2")
_CMD_ITEMS = [CMD_NAMES[i] for i in sorted(CMD_NAMES)]


class MidiGrid(QTableWidget):
    """`bind(cells)` populates the grid; edits write straight into each MidiCell's parent
    `values` list, so the owning Frame stays lossless."""

    edited = Signal()

    def __init__(self, parent=None):
        super().__init__(0, len(COLUMNS), parent)
        self.setHorizontalHeaderLabels(COLUMNS)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.setColumnWidth(0, 32)
        self.setMinimumHeight(260)
        self._cells: list[MidiCell] = []

    def bind(self, cells: list[MidiCell]) -> None:
        self._cells = cells
        self.setRowCount(len(cells))
        for row, cell in enumerate(cells):
            self._build_row(row, cell)

    def _build_row(self, row: int, cell: MidiCell) -> None:
        num_item = QTableWidgetItem(str(row + 1))
        num_item.setFlags(num_item.flags() & ~Qt.ItemIsEditable)
        self.setItem(row, 0, num_item)

        cmd_box = QComboBox()
        cmd_box.addItems(_CMD_ITEMS)
        cmd_box.setCurrentIndex(cell.cmd_index)
        cmd_box.currentIndexChanged.connect(lambda idx, c=cell: self._set_cmd(c, idx))
        self.setCellWidget(row, 1, cmd_box)

        chan_box = QSpinBox()
        chan_box.setRange(0, 16)
        chan_box.setValue(cell.channel)
        chan_box.valueChanged.connect(lambda v, c=cell: self._set_field(c, "channel", v))
        self.setCellWidget(row, 2, chan_box)

        d1_box = QSpinBox()
        d1_box.setRange(0, 255)
        d1_box.setValue(cell.data1)
        d1_box.valueChanged.connect(lambda v, c=cell: self._set_field(c, "data1", v))
        self.setCellWidget(row, 3, d1_box)

        d2_box = QSpinBox()
        d2_box.setRange(0, 255)
        d2_box.setValue(cell.data2)
        d2_box.valueChanged.connect(lambda v, c=cell: self._set_field(c, "data2", v))
        self.setCellWidget(row, 4, d2_box)

    def _set_cmd(self, cell: MidiCell, idx: int) -> None:
        cell.cmd_index = idx
        self.edited.emit()
        # Selecting "no command" clears channel/data -- refresh the row to show that.
        row = self._cells.index(cell)
        self._build_row(row, cell)

    def _set_field(self, cell: MidiCell, attr: str, v: int) -> None:
        setattr(cell, attr, v)
        self.edited.emit()
