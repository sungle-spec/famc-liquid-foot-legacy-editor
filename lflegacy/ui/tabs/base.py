"""Shared base for tabs that page through one record type."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ...codec.dump import Dump
from ...model import wrap


class RecordTab(QWidget):
    """Subclasses set RECORD_TYPE and implement `_on_count_changed(n)` / `_load_index(idx)`
    to populate their widgets from `self.current_record()`. `dirty` should be emitted by
    subclasses whenever a bound widget edits the underlying Frame."""

    dirty = Signal()
    RECORD_TYPE: int = 0

    def __init__(self):
        super().__init__()
        self._dump: Dump | None = None
        self._frames: list = []
        self._index = 0

    def set_dump(self, dump: Dump) -> None:
        self._dump = dump
        self._frames = sorted(dump.by_type(self.RECORD_TYPE), key=lambda f: f.rec_num)
        self._index = 0
        self._on_count_changed(len(self._frames))
        self._load_index(0)

    def reload(self) -> None:
        """Re-read from the dump, staying on the same record."""
        if self._dump is None:
            return
        rec_num = self.current_frame().rec_num if self._frames else 0
        self._frames = sorted(self._dump.by_type(self.RECORD_TYPE), key=lambda f: f.rec_num)
        self._index = next((i for i, f in enumerate(self._frames) if f.rec_num == rec_num), 0)
        index = self._index
        self._on_count_changed(len(self._frames))
        self._index = index
        self._load_index(index)

    def _on_count_changed(self, n: int) -> None:
        raise NotImplementedError

    def _load_index(self, idx: int) -> None:
        raise NotImplementedError

    def current_frame(self):
        if not self._frames:
            return None
        return self._frames[self._index]

    def current_record(self):
        f = self.current_frame()
        return wrap(f) if f is not None else None

    def goto(self, idx: int) -> None:
        if not self._frames:
            return
        idx = max(0, min(idx, len(self._frames) - 1))
        if idx == self._index:
            return
        self._index = idx
        self._load_index(idx)
