"""A themed table for editing a list of 3-byte MIDI message cells (model.midi.MidiCell).
Used by Presets/Songs/IA-Switches for their MIDI command lists."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHeaderView, QSpinBox, QTableWidget, QTableWidgetItem

from ..model import midi as M
from ..model.midi import CMD_NAMES, CMD_NONE, CMD_SPECIAL, SPECIAL_COMMANDS, MidiCell

COLUMNS = ("MSG #", "Command", "Midi Channel", "Data 1", "Data 2")
_CMD_ITEMS = [CMD_NAMES[i] for i in sorted(CMD_NAMES)]


def channel_labels(names: list[str]) -> list[str]:
    """16 dropdown labels: the GLOBAL tab's device name, or "Midi N" where blank."""
    return [
        (names[i].strip() if i < len(names) and names[i].strip() else f"Midi {i + 1}")
        for i in range(16)
    ]


class MidiGrid(QTableWidget):
    """`bind(cells)` populates the grid; edits write straight into each MidiCell's parent
    `values` list, so the owning Frame stays lossless.

    When a row's Command is SPECIAL the "Midi Channel" column lists the 16 special sub-commands
    instead, and the choice is stored in Data 1, not the channel (MidiCommandTable.java
    setMidiChannel, ~L304-320).

    What the data columns show depends on the target channel, exactly as in the original:
    PC # is one wide number (0-383 / 0-999) for channels named AXE-FX / ECLIPSE, and is shifted
    by one where GLOBAL's "preset display offset" is ticked. See model.midi.data1_spec & co."""

    edited = Signal()

    def __init__(self, parent=None):
        super().__init__(0, len(COLUMNS), parent)
        self.setHorizontalHeaderLabels(COLUMNS)
        self.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.setColumnWidth(0, 52)
        self.setMinimumHeight(260)
        self._cells: list[MidiCell] = []
        self._device_names: list[str] = channel_labels([])
        self._offsets: list[bool] = [False] * 16

    def set_device_names(self, names: list[str], offsets: list[bool] | None = None) -> None:
        """`names`: device names for MIDI channels 1-16 (blank -> "Midi N"). `offsets`: the
        per-channel "preset display offset" flags."""
        self._device_names = channel_labels(names)
        self._offsets = list(offsets) if offsets is not None else [False] * 16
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
        cmd_box.currentIndexChanged.connect(lambda idx, r=row: self._set_cmd(r, idx))
        self.setCellWidget(row, 1, cmd_box)

        chan_box = QComboBox()
        if cell.cmd_index == CMD_SPECIAL:
            chan_box.addItems(SPECIAL_COMMANDS)
            chan_box.setCurrentIndex(cell.data1 if cell.data1 < len(SPECIAL_COMMANDS) else -1)
        elif cell.cmd_index != CMD_NONE:
            chan_box.addItems(self._device_names)
            chan_box.setCurrentIndex(cell.channel)
        chan_box.setEnabled(cell.cmd_index != CMD_NONE)
        chan_box.currentIndexChanged.connect(lambda idx, r=row: self._set_channel(r, idx))
        self.setCellWidget(row, 2, chan_box)

        name, offset = self._target(cell)
        self._data_box(row, 3, M.data1_spec(cell, name, offset), M.shown_data1(cell, name, offset),
                       lambda v, c=cell: M.store_data1(c, v, *self._target(c)))
        self._data_box(row, 4, M.data2_spec(cell), M.shown_data2(cell),
                       lambda v, c=cell: M.store_data2(c, v))

    def _target(self, cell: MidiCell) -> tuple[str, bool]:
        return self._device_names[cell.channel], self._offsets[cell.channel]

    def _data_box(self, row: int, col: int, spec, shown: int, store) -> None:
        box = QSpinBox()
        if spec.used:
            # Never narrow below what is stored: opening a record must not alter it.
            box.setRange(min(spec.lo, shown), max(spec.hi, shown))
            box.setValue(shown)
            box.setToolTip(f"{spec.lo}-{spec.hi}")
        else:
            box.setSpecialValueText(" ")  # blank, like the original's unused cells
            box.setEnabled(False)
        box.valueChanged.connect(lambda v: (store(v), self.edited.emit()))
        self.setCellWidget(row, col, box)

    def _set_cmd(self, row: int, idx: int) -> None:
        cell = self._cells[row]
        if idx < 0 or idx == cell.cmd_index:
            return
        cell.cmd_index = idx
        cell.data1 = cell.data2 = 0  # MidiCommandTable.java setMidiCommand (~L290-294)
        self._clamp_data2(cell)
        self._changed(row)

    def _set_channel(self, row: int, idx: int) -> None:
        cell = self._cells[row]
        if idx < 0:
            return
        if cell.cmd_index == CMD_SPECIAL:
            cell.data1 = idx
            self._clamp_data2(cell)
        else:
            cell.channel = idx
        self._changed(row)

    @staticmethod
    def _clamp_data2(cell: MidiCell) -> None:
        spec = M.data2_spec(cell)
        if spec.used:
            M.store_data2(cell, max(spec.lo, min(spec.hi, M.shown_data2(cell))))

    def _changed(self, row: int) -> None:
        """Command/channel decide what the other columns mean, so rebuild the row."""
        self._build_row(row, self._cells[row])
        self.edited.emit()
