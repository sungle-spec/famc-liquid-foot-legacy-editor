"""Names for the 64 IA switches.

The pedal has nowhere to store these, so (like the original editor) they are kept on this
computer and shared by every file you open. They are never sent to the device or put in a .syx."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, QStandardPaths, Signal

COUNT = 64
MAX_LENGTH = 32


def default_path() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)
    return Path(base) / "famc-liquid-foot-legacy-editor" / "ia_switch_names.json"


class IANames(QObject):
    changed = Signal()

    def __init__(self, path: Path | None = None, parent=None):
        super().__init__(parent)
        self.path = path or default_path()
        self._names = [""] * COUNT
        try:
            stored = json.loads(self.path.read_text(encoding="utf-8"))
            for n, name in enumerate(stored[:COUNT]):
                self._names[n] = str(name)[:MAX_LENGTH]
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError):
            self._names = [""] * COUNT
            self._set_aside()

    def _set_aside(self) -> None:
        """Keep an unreadable file rather than overwriting it on the next edit."""
        try:
            os.replace(self.path, self.path.with_suffix(".unreadable"))
        except OSError:
            pass

    def get(self, n: int) -> str:
        """n: 0-63."""
        return self._names[n]

    def label(self, n: int) -> str:
        """"IA #5 - Drive", or just "IA #5" if unnamed."""
        return f"IA #{n + 1}" + (f" - {self._names[n]}" if self._names[n] else "")

    def set(self, n: int, name: str) -> None:
        """Saves at once. Raises OSError if it can't; the name still applies to this session."""
        name = name.strip()[:MAX_LENGTH]
        if name == self._names[n]:
            return
        self._names[n] = name
        self.changed.emit()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._names, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)
