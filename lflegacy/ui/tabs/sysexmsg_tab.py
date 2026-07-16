"""SYSEX MSGS tab: a single 140-row table (# | Name | Link | 01..16), matching the original's
one-screen sysex library view. The header's record spinner and To/From Device buttons operate
on whichever row is selected -- selecting a row in the table also moves the spinner, and vice
versa -- since single-record transfer still needs one "current" record."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout

from ...model import wrap
from ...model.sysexmsg import DATA_LEN, NAME_LEN
from ..components import RecordHeader
from .base import RecordTab

COLUMNS = ["#", "Name", "Link"] + [f"{i + 1:02d}" for i in range(DATA_LEN)]


class SysexMsgTab(RecordTab):
    RECORD_TYPE = 6

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("Sysex Msg", has_name=False)
        self.header.record_changed.connect(self.goto)
        lay.addWidget(self.header)

        toolbar = QHBoxLayout()
        toolbar.addStretch(1)
        self.hex_toggle = QCheckBox("Hex")
        self.hex_toggle.toggled.connect(self._redraw_data_columns)
        toolbar.addWidget(self.hex_toggle)
        lay.addLayout(toolbar)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setColumnWidth(0, 36)
        self.table.setColumnWidth(2, 50)
        self.table.setMinimumHeight(420)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.currentCellChanged.connect(self._on_row_selected)
        lay.addWidget(self.table)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)
        self._rebuild_table()

    def _rebuild_table(self) -> None:
        self._loading = True
        self.table.setRowCount(len(self._frames))
        for row, frame in enumerate(self._frames):
            self._build_row(row, frame)
        self._loading = False

    def _build_row(self, row: int, frame) -> None:
        msg = wrap(frame)
        num_item = QTableWidgetItem(str(frame.rec_num + 1))
        num_item.setFlags(num_item.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, 0, num_item)
        self.table.setItem(row, 1, QTableWidgetItem(msg.name))
        self.table.setItem(row, 2, QTableWidgetItem(str(msg.link)))
        for i, v in enumerate(msg.data):
            self.table.setItem(row, 3 + i, QTableWidgetItem(self._fmt(v)))

    def _fmt(self, v: int) -> str:
        return f"{v:02X}" if self.hex_toggle.isChecked() else str(v)

    def _redraw_data_columns(self) -> None:
        self._loading = True
        for row, frame in enumerate(self._frames):
            msg = wrap(frame)
            for i, v in enumerate(msg.data):
                item = self.table.item(row, 3 + i)
                if item is not None:
                    item.setText(self._fmt(v))
        self._loading = False

    def _load_index(self, idx: int) -> None:
        if 0 <= idx < self.table.rowCount():
            self.table.blockSignals(True)
            self.table.setCurrentCell(idx, 1)
            self.table.scrollToItem(self.table.item(idx, 1))
            self.table.blockSignals(False)

    def _on_row_selected(self, row: int, *_args) -> None:
        if self._loading or row < 0 or row == self._index:
            return
        self._index = row
        self.header.set_index(row)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading:
            return
        row, col = item.row(), item.column()
        if row >= len(self._frames):
            return
        msg = wrap(self._frames[row])
        text = item.text().strip()
        try:
            if col == 1:
                msg.name = text[:NAME_LEN]
            elif col == 2:
                msg.link = max(0, min(140, int(text or 0)))
            elif col >= 3:
                base = 16 if self.hex_toggle.isChecked() else 10
                msg.set_data_byte(col - 3, max(0, min(255, int(text or "0", base))))
        except ValueError:
            pass
        self._loading = True
        self._build_row(row, self._frames[row])
        self.table.setCurrentCell(row, col)
        self._loading = False
        self.dirty.emit()
