"""SYSEX MSGS tab: a 140-message user sysex library."""
from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QGroupBox, QLabel, QSpinBox, QVBoxLayout

from ...model.sysexmsg import DATA_LEN
from ..components import RecordHeader
from .base import RecordTab


class SysexMsgTab(RecordTab):
    RECORD_TYPE = 6

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        self.header = RecordHeader("Sysex Msg", has_name=True)
        self.header.record_changed.connect(self.goto)
        self.header.edited.connect(self.dirty)
        lay.addWidget(self.header)

        link_row = QGridLayout()
        link_row.addWidget(QLabel("Link to msg (0=none, 1-140)"), 0, 0)
        self.link = QSpinBox()
        self.link.setRange(0, 140)
        self.link.valueChanged.connect(self._on_link)
        link_row.addWidget(self.link, 0, 1)
        lay.addLayout(link_row)

        data_box = QGroupBox("Data Bytes (16, decimal 0-255)")
        data_box.setObjectName("section")
        dg = QGridLayout(data_box)
        self.data_boxes: list[QSpinBox] = []
        for i in range(DATA_LEN):
            dg.addWidget(QLabel(f"{i:02d}"), i // 8, (i % 8) * 2)
            box = QSpinBox()
            box.setRange(0, 255)
            box.valueChanged.connect(lambda v, idx=i: self._on_byte(idx, v))
            self.data_boxes.append(box)
            dg.addWidget(box, i // 8, (i % 8) * 2 + 1)
        lay.addWidget(data_box)
        lay.addStretch(1)

        self._loading = False

    def _on_count_changed(self, n: int) -> None:
        self.header.set_count(n)

    def _load_index(self, idx: int) -> None:
        msg = self.current_record()
        if msg is None:
            return
        self._loading = True
        self.header.set_index(idx)
        self.header.bind_name(lambda: msg.name, self._set_name)
        self.link.setValue(msg.link)
        data = msg.data
        for i, box in enumerate(self.data_boxes):
            box.blockSignals(True)
            box.setValue(data[i])
            box.blockSignals(False)
        self._loading = False

    def _set_name(self, text: str) -> None:
        msg = self.current_record()
        if msg is not None:
            msg.name = text

    def _on_link(self, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.link = v
            self.dirty.emit()

    def _on_byte(self, idx: int, v: int) -> None:
        if self._loading:
            return
        r = self.current_record()
        if r:
            r.set_data_byte(idx, v)
            self.dirty.emit()
