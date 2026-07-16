"""A themed table for editing a list of 3-byte MIDI message cells (model.midi.MidiCell).
Used by Presets/Songs/IA-Switches for their MIDI command lists."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHeaderView, QSpinBox, QTableWidget, QTableWidgetItem

from ..model.midi import CMD_NAMES, CMD_NONE, CMD_PC, CMD_SPECIAL, SPECIAL_COMMANDS, MidiCell

COLUMNS = ("MSG #", "Command", "Midi Channel", "Data 1", "Data 2")
_CMD_ITEMS = [CMD_NAMES[i] for i in sorted(CMD_NAMES)]
_DEFAULT_CHANNEL_NAMES = [f"Midi {n}" for n in range(1, 17)]


class MidiGrid(QTableWidget):
    """`bind(cells)` populates the grid; edits write straight into each MidiCell's parent
    `values` list, so the owning Frame stays lossless.

    The "Midi Channel" column mirrors the original editor: it normally lists device names
    (from the GLOBAL tab's MIDI Device Names, pushed in via `set_device_names()`), but when a
    row's Command is SPECIAL, that same column swaps to the 16 special sub-commands (TUNER,
    STEP, ...) instead. The original wires one combobox editor to the channel column and
    reloads its item list per row (MidiCommandTable.java setCurrentRow, ~L515-525); its value
    target also switches -- `setMidiChannel(n, String)` (~L304-312) writes the chosen index
    into `data[n][2]` (Data1) when Command==SPECIAL, not `data[n][1]` (the real MIDI channel).
    So the special-command selection here is backed by `MidiCell.data1`, and the Data1 spin
    box is disabled while SPECIAL is selected (matching `SpinEditor1.blockEdit = true` in the
    same source)."""

    edited = Signal()

    def __init__(self, parent=None):
        super().__init__(0, len(COLUMNS), parent)
        self.setHorizontalHeaderLabels(COLUMNS)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.setColumnWidth(0, 52)
        self.setMinimumHeight(260)
        self._cells: list[MidiCell] = []
        self._device_names: list[str] = list(_DEFAULT_CHANNEL_NAMES)

    def set_device_names(self, names: list[str]) -> None:
        """`names`: up to 16 device names for MIDI channels 1-16, in order (as configured on
        the GLOBAL tab). Blank entries fall back to "Midi N"."""
        names = list(names)[:16]
        self._device_names = [
            (names[i].strip() if i < len(names) and names[i].strip() else f"Midi {i + 1}")
            for i in range(16)
        ]
        for row, cell in enumerate(self._cells):
            self._build_row(row, cell)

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

        special = cell.cmd_index == CMD_SPECIAL
        chan_box = QComboBox()
        chan_box.addItems(SPECIAL_COMMANDS if special else self._device_names)
        current = cell.data1 if special else cell.channel
        chan_box.setCurrentIndex(min(current, chan_box.count() - 1))
        chan_box.setEnabled(cell.cmd_index != CMD_NONE)
        chan_attr = "data1" if special else "channel"
        chan_box.currentIndexChanged.connect(lambda idx, c=cell, a=chan_attr: self._set_field(c, a, idx))
        self.setCellWidget(row, 2, chan_box)

        d1_box = QSpinBox()
        d1_box.setRange(0, 255)
        d1_box.setValue(cell.data1)
        d1_box.setEnabled(cell.cmd_index not in (CMD_NONE, CMD_SPECIAL))
        d1_box.valueChanged.connect(lambda v, c=cell: self._set_field(c, "data1", v))
        self.setCellWidget(row, 3, d1_box)

        d2_box = QSpinBox()
        d2_box.setRange(0, 255)
        d2_box.setValue(cell.data2)
        d2_box.setEnabled(cell.cmd_index not in (CMD_NONE, CMD_PC))
        d2_box.valueChanged.connect(lambda v, c=cell: self._set_field(c, "data2", v))
        self.setCellWidget(row, 4, d2_box)

    def _set_cmd(self, cell: MidiCell, idx: int) -> None:
        cell.cmd_index = idx
        self.edited.emit()
        # Selecting a new command changes what the channel/data columns mean -- rebuild.
        row = self._cells.index(cell)
        self._build_row(row, cell)

    def _set_field(self, cell: MidiCell, attr: str, v: int) -> None:
        setattr(cell, attr, v)
        self.edited.emit()
