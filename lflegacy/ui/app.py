"""Main application window: a QTabWidget hosting the seven legacy editor tabs, plus
file open/save. Device transfer is wired in a later phase (see docs/LEGACY_PROTOCOL.md)."""
from __future__ import annotations

import sys

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QTabWidget,
    QToolBar,
)

from ..codec.dump import Dump
from .tabs import (
    GlobalTab,
    IASwitchTab,
    PresetSorterTab,
    PresetsTab,
    SetlistsTab,
    SongsTab,
    SysexMsgTab,
)
from .theme import build_stylesheet

TAB_ORDER = (
    ("Presets", "preset_tab"),
    ("Preset Sorter", "sorter_tab"),
    ("Global", "global_tab"),
    ("Songs", "song_tab"),
    ("Set Lists", "setlist_tab"),
    ("IA Switches", "iaswitch_tab"),
    ("Sysex Msgs", "sysexmsg_tab"),
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Liquid Foot Legacy Editor")
        self.resize(1150, 820)
        self._dump: Dump | None = None
        self._path: str | None = None
        self._dirty = False

        self.preset_tab = PresetsTab()
        self.sorter_tab = PresetSorterTab()
        self.global_tab = GlobalTab()
        self.song_tab = SongsTab()
        self.setlist_tab = SetlistsTab()
        self.iaswitch_tab = IASwitchTab()
        self.sysexmsg_tab = SysexMsgTab()

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        for title, attr in TAB_ORDER:
            tab = getattr(self, attr)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidget(tab)
            self.tabs.addTab(scroll, title)
            tab.dirty.connect(self._mark_dirty)

        self._build_toolbar()
        self._build_menu()
        self.statusBar()
        self._update_title()
        self.setEnabled(False)  # no dump loaded yet

    def _build_toolbar(self) -> None:
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)
        open_act = QAction("Open...", self)
        open_act.triggered.connect(self.open_file)
        tb.addAction(open_act)
        save_act = QAction("Save", self)
        save_act.triggered.connect(self.save_file)
        tb.addAction(save_act)
        save_as_act = QAction("Save As...", self)
        save_as_act.triggered.connect(self.save_file_as)
        tb.addAction(save_as_act)

    def _build_menu(self) -> None:
        menu = self.menuBar().addMenu("&File")
        menu.addAction("Open...", self.open_file)
        menu.addAction("Save", self.save_file)
        menu.addAction("Save As...", self.save_file_as)
        menu.addSeparator()
        menu.addAction("Quit", self.close)

    # --- file I/O --------------------------------------------------------------------------

    def open_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open .syx", "", "Sysex Files (*.syx);;All Files (*)")
        if not path:
            return
        try:
            dump = Dump.load(path)
        except OSError as e:
            QMessageBox.critical(self, "Open failed", str(e))
            return
        self.load_dump(dump)
        self._path = path
        self._dirty = False
        self._update_title()

    def load_dump(self, dump: Dump) -> None:
        self._dump = dump
        for _title, attr in TAB_ORDER:
            getattr(self, attr).set_dump(dump)
        self.setEnabled(True)

    def save_file(self) -> None:
        if self._dump is None:
            return
        if self._path is None:
            self.save_file_as()
            return
        self._dump.save(self._path)
        self._dirty = False
        self._update_title()

    def save_file_as(self) -> None:
        if self._dump is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save .syx", "", "Sysex Files (*.syx)")
        if not path:
            return
        self._dump.save(path)
        self._path = path
        self._dirty = False
        self._update_title()

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_title()

    def _update_title(self) -> None:
        name = self._path or "Untitled"
        star = "*" if self._dirty else ""
        self.setWindowTitle(f"Liquid Foot Legacy Editor — {name}{star}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(build_stylesheet())
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
