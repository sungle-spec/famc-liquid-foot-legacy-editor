"""Generic background worker for device-session calls, so the UI thread never blocks on
MIDI I/O. Wraps any zero-argument callable (typically a DeviceSession method bound with the
arguments already applied via a lambda/partial)."""
from __future__ import annotations

import threading
from typing import Callable

from PySide6.QtCore import QThread, Signal


class TransferRunner(QThread):
    ok = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str)  # done, total, label

    def __init__(self, fn: Callable[[], object], parent=None):
        super().__init__(parent)
        self._fn = fn
        self.cancel_event = threading.Event()

    def progress_cb(self, done: int, total: int, label) -> None:
        self.progress.emit(done, total, str(label))

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            result = self._fn()
        except Exception as e:  # noqa: BLE001 -- surface any comms error to the UI thread
            self.failed.emit(str(e))
        else:
            self.ok.emit(result)
