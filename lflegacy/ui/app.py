"""Main application window: a QTabWidget hosting the seven legacy editor tabs, file
open/save, and device transfer over MIDI. See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QScrollArea,
    QTabWidget,
    QToolBar,
)

from ..codec.dump import Dump
from ..comms.errors import CommsError
from ..comms.transport import MidiTransport
from .device_panel import DevicePanel
from .device_session import DeviceSession
from .firmware_dialog import FirmwareLoaderDialog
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
from .transfer_runner import TransferRunner

TAB_ORDER = (
    ("Presets", "preset_tab"),
    ("Preset Sorter", "sorter_tab"),
    ("Global", "global_tab"),
    ("Songs", "song_tab"),
    ("Set Lists", "setlist_tab"),
    ("IA Switches", "iaswitch_tab"),
    ("Sysex Msgs", "sysexmsg_tab"),
)

# Tabs with a per-record header (RecordHeader) exposing To/From Device transfer buttons.
PER_RECORD_TABS = ("preset_tab", "song_tab", "setlist_tab", "iaswitch_tab", "sysexmsg_tab")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Liquid Foot Legacy Editor")
        self.resize(1150, 820)
        self._dump: Dump | None = None
        self._path: str | None = None
        self._dirty = False
        self._session: DeviceSession | None = None
        self._runner: TransferRunner | None = None
        self._advisory_shown = False
        self._settings = QSettings("famc-liquid-foot-legacy-editor", "lflegacy")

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

        for attr in PER_RECORD_TABS:
            tab = getattr(self, attr)
            tab.header.transfer.connect(lambda kind, t=tab: self._on_transfer(t, kind))

        self._build_device_panel()
        self._build_toolbar()
        self._build_menu()
        self.statusBar()
        self._update_title()
        self.tabs.setEnabled(False)  # no dump loaded yet -- toolbar/device panel stay usable
        self._restore_port_settings()

    def _build_device_panel(self) -> None:
        self.device_panel = DevicePanel()
        self.device_panel.connect_requested.connect(self._on_connect_requested)
        self.device_panel.disconnect_requested.connect(self._on_disconnect_requested)
        self.device_panel.delay_changed.connect(self._on_delay_changed)
        dock = QDockWidget("Device", self)
        dock.setObjectName("deviceDock")
        dock.setFeatures(QDockWidget.NoDockWidgetFeatures)
        dock.setWidget(self.device_panel)
        self.addDockWidget(Qt.TopDockWidgetArea, dock)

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
        tb.addSeparator()
        pull_act = QAction("Pull Full Dump", self)
        pull_act.triggered.connect(self.pull_full_dump)
        tb.addAction(pull_act)
        push_act = QAction("Push Full Dump", self)
        push_act.triggered.connect(self.push_full_dump)
        tb.addAction(push_act)
        tb.addSeparator()
        verify_act = QAction("Verify Current Record", self)
        verify_act.setToolTip(
            "Read back the current tab's record from the device and compare it against "
            "what's in the open file -- the only honest confirmation a fire-and-forget "
            "write actually landed."
        )
        verify_act.triggered.connect(self.verify_current_record)
        tb.addAction(verify_act)

    def _build_menu(self) -> None:
        menu = self.menuBar().addMenu("&File")
        menu.addAction("Open...", self.open_file)
        menu.addAction("Save", self.save_file)
        menu.addAction("Save As...", self.save_file_as)
        menu.addSeparator()
        menu.addAction("Quit", self.close)

        tools = self.menuBar().addMenu("&Tools")
        fw_act = QAction("Firmware Loader...", self)
        fw_act.setToolTip(
            "Send a firmware image to the device. Can permanently damage your hardware -- "
            "see docs/FIRMWARE_LOADER.md before use."
        )
        fw_act.triggered.connect(self.open_firmware_loader)
        tools.addAction(fw_act)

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
        self.tabs.setEnabled(True)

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

    def open_firmware_loader(self) -> None:
        resp = QMessageBox.warning(
            self,
            "Open Firmware Loader?",
            "Firmware flashing can permanently damage (\"brick\") your device. This editor "
            "has never been tested against real hardware, and there is no known-good "
            "firmware sample for this device family to verify a file against -- see "
            "docs/FIRMWARE_LOADER.md.\n\nOpen the loader anyway?",
            QMessageBox.Cancel | QMessageBox.Yes,
            QMessageBox.Cancel,
        )
        if resp != QMessageBox.Yes:
            return
        dialog = FirmwareLoaderDialog(self)
        dialog.exec()

    def _mark_dirty(self) -> None:
        self._dirty = True
        self._update_title()

    def _update_title(self) -> None:
        name = self._path or "Untitled"
        star = "*" if self._dirty else ""
        self.setWindowTitle(f"Liquid Foot Legacy Editor — {name}{star}")

    # --- device connection -------------------------------------------------------------------

    def _restore_port_settings(self) -> None:
        out_name = self._settings.value("midi/out", "")
        in_name = self._settings.value("midi/in", "")
        if out_name:
            idx = self.device_panel.out_box.findText(out_name)
            if idx >= 0:
                self.device_panel.out_box.setCurrentIndex(idx)
        if in_name:
            idx = self.device_panel.in_box.findText(in_name)
            if idx >= 0:
                self.device_panel.in_box.setCurrentIndex(idx)

    def _on_connect_requested(self, out_name: str, in_name: str) -> None:
        self.device_panel.set_connecting()
        self._settings.setValue("midi/out", out_name)
        self._settings.setValue("midi/in", in_name)

        def do_connect():
            transport = MidiTransport(out_name, in_name)
            session = DeviceSession(transport)
            info = session.connect()
            return session, info

        self._run_background(
            do_connect,
            on_ok=self._on_connected,
            on_fail=lambda msg: self.device_panel.set_disconnected(f"Connect failed: {msg}"),
        )

    def _on_connected(self, result) -> None:
        session, info = result
        self._session = session
        model = "Junior" if info.is_jr else "Pro"
        self.device_panel.set_connected(f"{model} · fw {info.fw_major}.{info.fw_minor:02d}")

    def _on_disconnect_requested(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
        self.device_panel.set_disconnected()

    def _on_delay_changed(self, seconds: float) -> None:
        if self._session is not None:
            self._session.timing.inter_record_delay = seconds

    # --- per-record transfer (RecordHeader's To/From Device buttons) -----------------------

    def _on_transfer(self, tab, kind: str) -> None:
        if self._session is None:
            QMessageBox.warning(self, "Not connected", "Connect to a device first.")
            return
        if kind in ("to", "all_to") and not self._confirm_send_advisory():
            return
        if kind == "from":
            self._transfer_one_from(tab)
        elif kind == "to":
            self._transfer_one_to(tab)
        elif kind == "all_from":
            self._transfer_all(tab, pull=True)
        elif kind == "all_to":
            self._transfer_all(tab, pull=False)

    def _transfer_one_from(self, tab) -> None:
        frame = tab.current_frame()
        if frame is None:
            return
        try:
            new_frame = self._session.pull_record(tab.RECORD_TYPE, frame.rec_num)
        except CommsError as e:
            QMessageBox.critical(self, "Read failed", str(e))
            return
        self._dump.put(new_frame)
        tab.set_dump(self._dump)
        self._mark_dirty()

    def _transfer_one_to(self, tab) -> None:
        frame = tab.current_frame()
        if frame is None:
            return
        try:
            self._session.push_record(frame)
        except CommsError as e:
            QMessageBox.critical(self, "Send failed", str(e))

    def verify_current_record(self) -> None:
        """Read back the active tab's current record and compare it against the open file --
        the only honest confirmation a fire-and-forget write actually landed."""
        if self._session is None:
            QMessageBox.warning(self, "Not connected", "Connect to a device first.")
            return
        scroll = self.tabs.currentWidget()
        tab = scroll.widget() if scroll is not None else None
        frame = tab.current_frame() if tab is not None and hasattr(tab, "current_frame") else None
        if frame is None:
            QMessageBox.information(self, "Nothing to verify", "This tab has no selected record.")
            return
        try:
            matches = self._session.read_back_compare(frame)
        except CommsError as e:
            QMessageBox.critical(self, "Verify failed", str(e))
            return
        if matches:
            QMessageBox.information(self, "Verified", "Device matches the open file for this record.")
        else:
            QMessageBox.warning(
                self, "Mismatch",
                "The device's copy of this record differs from the open file. "
                "Use From Device to pull the device's actual content.",
            )

    def _transfer_all(self, tab, *, pull: bool) -> None:
        from ..model.constants import RECORD_COUNTS

        record_type = tab.RECORD_TYPE
        count = RECORD_COUNTS[record_type]
        if pull:
            fn = lambda: self._session.pull_type(record_type, list(range(count)))
        else:
            frames = list(self._dump.by_type(record_type))
            fn = lambda: self._session.push_frames(frames)

        def on_ok(result):
            if pull:
                for frame in result:
                    self._dump.put(frame)
                tab.set_dump(self._dump)
            self._mark_dirty()

        self._run_background(fn, on_ok=on_ok, on_fail=lambda msg: QMessageBox.critical(self, "Transfer failed", msg))

    # --- full dump ---------------------------------------------------------------------------

    def pull_full_dump(self) -> None:
        if self._session is None:
            QMessageBox.warning(self, "Not connected", "Connect to a device first.")
            return
        self._run_background(
            self._session.pull_full_dump,
            on_ok=lambda dump: (self.load_dump(dump), self._mark_dirty()),
            on_fail=lambda msg: QMessageBox.critical(self, "Pull failed", msg),
        )

    def push_full_dump(self) -> None:
        if self._session is None:
            QMessageBox.warning(self, "Not connected", "Connect to a device first.")
            return
        if self._dump is None:
            QMessageBox.warning(self, "Nothing to push", "Open or pull a dump first.")
            return
        if not self._confirm_send_advisory():
            return
        self._run_background(
            lambda: self._session.push_full_dump(self._dump),
            on_ok=lambda _r: None,
            on_fail=lambda msg: QMessageBox.critical(self, "Push failed", msg),
        )

    # --- helpers -------------------------------------------------------------------------------

    def _confirm_send_advisory(self) -> bool:
        if self._advisory_shown:
            return True
        resp = QMessageBox.question(
            self,
            "Before sending",
            "Put the device in Advanced MIDI mode (Utility menu → \"MIDI READY...\") "
            "before sending data, per the manual. Writes are fire-and-forget — this "
            "editor cannot confirm a write succeeded; use a From-Device read-back to verify.\n\n"
            "Continue?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resp == QMessageBox.Yes:
            self._advisory_shown = True
            return True
        return False

    def _run_background(self, fn, *, on_ok, on_fail) -> None:
        progress = QProgressDialog("Working...", "Cancel", 0, 0, self)
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(300)
        runner = TransferRunner(fn, parent=self)
        self._runner = runner

        def cleanup():
            progress.close()
            self._runner = None

        runner.ok.connect(lambda r: (cleanup(), on_ok(r)))
        runner.failed.connect(lambda msg: (cleanup(), on_fail(msg)))
        runner.progress.connect(lambda done, total, label: progress.setLabelText(f"{label} ({done}/{total})"))
        progress.canceled.connect(runner.cancel)
        runner.start()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(build_stylesheet())
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
