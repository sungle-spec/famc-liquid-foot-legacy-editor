"""PRESET SORTER tab: drag-and-drop preset reordering with automatic Song-reference
rewriting (lflegacy.reorder.move_preset)."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QInputDialog, QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from ...model import wrap
from ...reorder import move_preset


class PresetSorterTab(QWidget):
    dirty = Signal()
    RECORD_TYPE = 1

    def __init__(self):
        super().__init__()
        self._dump = None
        self._refreshing = False
        lay = QVBoxLayout(self)
        note = QLabel(
            "Drag a preset to reorder it. Moving a preset relocates its content to the new "
            "slot and rewrites every Song's preset-slot references so each song still "
            "selects the same preset by name. Double-click to rename. Edit > Copy and Paste put "
            "one preset's content into another slot."
        )
        note.setWordWrap(True)
        note.setObjectName("sectionNote")
        lay.addWidget(note)
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.InternalMove)
        self.list.model().rowsMoved.connect(self._on_rows_moved)
        self.list.itemDoubleClicked.connect(self._rename)
        lay.addWidget(self.list)

    def set_dump(self, dump) -> None:
        self._dump = dump
        self._refresh()

    def current_frame(self):
        item = self.list.currentItem()
        return self._dump.get(1, item.data(Qt.UserRole)) if item is not None else None

    def reload(self) -> None:
        if self._dump is not None:
            row = self.list.currentRow()
            self._refresh()
            self.list.setCurrentRow(row)

    def _rename(self, item) -> None:
        preset = wrap(self._dump.get(1, item.data(Qt.UserRole)))
        text, ok = QInputDialog.getText(self, "Rename Preset", "Enter New Preset Name", text=preset.name.strip())
        if ok:
            preset.name = text
            self.dirty.emit()
            self.reload()

    def _refresh(self) -> None:
        self._refreshing = True
        self.list.clear()
        frames = sorted(self._dump.by_type(self.RECORD_TYPE), key=lambda f: f.rec_num)
        for f in frames:
            preset = wrap(f)
            label = f"{f.rec_num + 1:03d} - {preset.name.strip() or '(empty)'}"
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, f.rec_num)
            self.list.addItem(item)
        self._refreshing = False

    def _on_rows_moved(self, parent, start, end, dest_parent, dest_row) -> None:
        if self._refreshing or self._dump is None:
            return
        src = start
        dst = dest_row if dest_row < start else dest_row - 1
        if src == dst:
            return
        move_preset(self._dump, src, dst)
        self.dirty.emit()
        QTimer.singleShot(0, self._refresh)
