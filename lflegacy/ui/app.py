"""Main application window: a QTabWidget hosting the eight editor tabs, file
open/save, and device transfer over MIDI. See docs/LEGACY_PROTOCOL.md."""
from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QScrollArea,
    QTabWidget,
    QToolBar,
)

from ..codec.dump import Dump
from ..codec.frame import TYPE_NAMES
from ..comms.errors import CommsError
from ..comms.transport import MidiTransport
from ..model import wrap
from ..model.blank import BLANKABLE_TYPES, add_missing, blank_values
from .device_panel import DevicePanel
from .device_session import DeviceSession
from .firmware_dialog import FirmwareLoaderDialog
from .ia_names import IANames
from .tabs import (
    GlobalTab,
    IASwitchTab,
    ModulesTab,
    PresetSorterTab,
    PresetsTab,
    SetlistsTab,
    SongsTab,
    SysexMsgTab,
)
from .theme import build_stylesheet
from .transfer_runner import TransferRunner

# Matches the original editor's tab order: PRESETS | SONGS | SET LISTS | IA SWITCHES |
# SYSEX MSGS | GLOBAL | Liquid-Foot Modules, with our own additions (Preset Sorter) last.
TAB_ORDER = (
    ("Presets", "preset_tab"),
    ("Songs", "song_tab"),
    ("Set Lists", "setlist_tab"),
    ("IA Switches", "iaswitch_tab"),
    ("Sysex Msgs", "sysexmsg_tab"),
    ("Global", "global_tab"),
    ("Liquid-Foot Modules", "modules_tab"),
    ("Preset Sorter", "sorter_tab"),
)

# Tabs with a per-record header (RecordHeader) exposing To/From Device transfer buttons.
PER_RECORD_TABS = ("preset_tab", "song_tab", "setlist_tab", "iaswitch_tab", "sysexmsg_tab")

# Tabs whose MidiGrid(s) should show GLOBAL's configured device names in the Midi Channel
# column, keyed by tab attr -> list of MidiGrid attr names on that tab.
MIDI_GRID_TABS = {
    "preset_tab": ("midi", "expression"),
    "song_tab": ("midi",),
    "iaswitch_tab": ("midi",),
}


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
        self._clipboard: dict[int, list[int]] = {}  # record type -> copied values
        self._settings = QSettings("famc-liquid-foot-legacy-editor", "lflegacy")

        self.preset_tab = PresetsTab()
        self.sorter_tab = PresetSorterTab()
        self.global_tab = GlobalTab()
        self.song_tab = SongsTab()
        self.setlist_tab = SetlistsTab()
        self.iaswitch_tab = IASwitchTab()
        self.sysexmsg_tab = SysexMsgTab()
        self.modules_tab = ModulesTab()

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        for title, attr in TAB_ORDER:
            tab = getattr(self, attr)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidget(tab)
            self.tabs.addTab(scroll, title)
            if hasattr(tab, "dirty"):
                tab.dirty.connect(self._mark_dirty)

        for attr in PER_RECORD_TABS:
            tab = getattr(self, attr)
            tab.header.transfer.connect(lambda kind, t=tab: self._on_transfer(t, kind))

        self.global_tab.dirty.connect(self._push_device_names)
        self.ia_names = IANames(parent=self)
        self.iaswitch_tab.set_names(self.ia_names)
        self.ia_names.changed.connect(self._push_ia_names)
        self._push_ia_names()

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
        for text, tip, slot in (
            ("New", "Clear the data on the current screen (Paste brings it back)", self.clear_record),
            ("Copy", "Copy the current record", self.copy_record),
            ("Paste", "Paste over the current record", self.paste_record),
        ):
            act = QAction(text, self)
            act.setToolTip(tip)
            act.triggered.connect(slot)
            tb.addAction(act)
        tb.addSeparator()

        self.midi_chip = QLabel("NOT CONNECTED")
        self.midi_chip.setObjectName("midiChip")
        self.midi_chip.setStyleSheet(
            "background:#5c1f1f; color:#f0a8a0; font-weight:800; padding:4px 10px; "
            "border-radius:4px;"
        )
        tb.addWidget(self.midi_chip)
        tb.addSeparator()

        get_single_act = QAction("Get Single Item From Liquid-Foot", self)
        get_single_act.setToolTip("Reads the current tab's selected record from the device.")
        get_single_act.triggered.connect(self._get_single_current)
        tb.addAction(get_single_act)
        refresh_act = QAction("Refresh Screen", self)
        refresh_act.setToolTip("Re-binds the current tab's widgets from the open file.")
        refresh_act.triggered.connect(self.refresh_screen)
        tb.addAction(refresh_act)
        tb.addSeparator()

        self.status_field = QLabel("")
        self.status_field.setObjectName("status")
        tb.addWidget(self.status_field)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction("New Blank Rig", self.new_file)
        file_menu.addAction("Load...", self.open_file)
        file_menu.addAction("Save", self.save_file)
        file_menu.addAction("Save As...", self.save_file_as)
        file_menu.addSeparator()
        file_menu.addAction("Add Missing Records...", self.add_missing_records)
        file_menu.addAction("Export Mappings...", self.export_mappings)
        file_menu.addSeparator()
        fw_act = QAction("Send Firmware...", self)
        fw_act.setToolTip(
            "Send a firmware image to the device. Can permanently damage your hardware -- "
            "see docs/FIRMWARE_LOADER.md before use."
        )
        fw_act.triggered.connect(self.open_firmware_loader)
        file_menu.addAction(fw_act)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)

        edit_menu = self.menuBar().addMenu("&Edit")
        edit_menu.addAction("Clear Record", self.clear_record)
        edit_menu.addAction("Copy Record", self.copy_record)
        edit_menu.addAction("Paste Record", self.paste_record)

        from_menu = self.menuBar().addMenu("&From Liquid-Foot")
        from_menu.addAction("Full Dump", self.pull_full_dump)
        from_menu.addSeparator()
        for title, attr in TAB_ORDER:
            if attr in PER_RECORD_TABS:
                from_menu.addAction(
                    f"Current {title} Record", lambda t=getattr(self, attr): self._on_transfer(t, "from")
                )

        from_menu.addAction("Global Settings", lambda: self._on_transfer(self.global_tab, "from"))

        to_menu = self.menuBar().addMenu("&To Liquid-Foot")
        to_menu.addAction("Full Dump", self.push_full_dump)
        to_menu.addSeparator()
        for title, attr in TAB_ORDER:
            if attr in PER_RECORD_TABS:
                to_menu.addAction(
                    f"Current {title} Record", lambda t=getattr(self, attr): self._on_transfer(t, "to")
                )

        to_menu.addAction("Global Settings", self._send_global)

        configure_menu = self.menuBar().addMenu("&Configure")
        configure_menu.addAction("MIDI Ports...", lambda: self.device_panel.setFocus())
        verify_act = QAction("Verify Current Record", self)
        verify_act.setToolTip(
            "Read back the current tab's record from the device and compare it against "
            "what's in the open file -- the only honest confirmation a fire-and-forget "
            "write actually landed."
        )
        verify_act.triggered.connect(self.verify_current_record)
        configure_menu.addAction(verify_act)

        help_menu = self.menuBar().addMenu("&Help")
        help_menu.addAction("About", self._show_about)

    def _show_about(self) -> None:
        QMessageBox.information(
            self,
            "About",
            "Liquid Foot Legacy Editor\n\n"
            "An unofficial, independent editor for the FAMC Liquid Foot Pro and Junior "
            "MIDI foot controllers. See README.md and USER_GUIDE.md.",
        )

    def _current_tab(self):
        scroll = self.tabs.currentWidget()
        return scroll.widget() if scroll is not None else None

    def _get_single_current(self) -> None:
        tab = self._current_tab()
        if tab is not None and hasattr(tab, "current_frame"):
            self._on_transfer(tab, "from")

    def refresh_screen(self) -> None:
        tab = self._current_tab()
        if hasattr(tab, "reload"):
            tab.reload()

    # --- record clipboard (the original's New / Copy / Paste) --------------------------------

    def _selected_frame(self):
        """The current screen's record, or None. Global is excluded: its record holds this
        unit's pedal calibration, so it isn't something to blank or paste."""
        tab = self._current_tab()
        if self._dump is None or tab is self.global_tab or not hasattr(tab, "current_frame"):
            return None
        return tab.current_frame()

    def copy_record(self) -> None:
        frame = self._selected_frame()
        if frame is not None:
            self._clipboard[frame.type] = list(frame.values)
            self.statusBar().showMessage(f"Copied record {frame.rec_num + 1}", 4000)

    def paste_record(self) -> None:
        frame = self._selected_frame()
        if frame is None or frame.type not in self._clipboard:
            self.statusBar().showMessage("Nothing to paste on this screen", 4000)
            return
        self._replace_values(frame, self._clipboard[frame.type])

    def clear_record(self) -> None:
        frame = self._selected_frame()
        if frame is not None:
            self.copy_record()  # as the original does, so Paste undoes it
            self._replace_values(frame, blank_values(frame.type))

    def _replace_values(self, frame, values: list[int]) -> None:
        # An old 99-byte Song has fewer fields than a current one; keep the record's own shape.
        frame.values[:] = (list(values) + frame.values[len(values):])[: len(frame.values)]
        self._reload_tabs()
        self._mark_dirty()

    def _reload_tabs(self) -> None:
        """Names appear on other tabs too (song slots, set lists, sorter), so refresh them all."""
        for _title, attr in TAB_ORDER:
            tab = getattr(self, attr)
            if hasattr(tab, "reload"):
                tab.reload()
        self._push_device_names()

    # --- file I/O --------------------------------------------------------------------------

    def open_file(self) -> None:
        if not self._confirm_discard():
            return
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

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        return QMessageBox.question(
            self, "Unsaved changes", "Discard the unsaved changes in the open file?",
            QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Cancel,
        ) == QMessageBox.Discard

    def closeEvent(self, event) -> None:
        if self.isVisible() and not self._confirm_discard():
            event.ignore()
            return
        super().closeEvent(event)

    def new_file(self) -> None:
        if not self._confirm_discard():
            return
        dump = Dump(frames=[])
        add_missing(dump, BLANKABLE_TYPES)
        self.load_dump(dump)
        self._path = None
        self._dirty = False
        self._update_title()

    def add_missing_records(self) -> None:
        """The original always holds all 64 IA switches and 140 sysex messages in memory; a file
        saved without them would otherwise leave those tabs empty."""
        if self._dump is None:
            return
        resp = QMessageBox.question(
            self, "Add missing records",
            "Add a blank record for every preset, song, set list, IA switch and sysex message "
            "this file doesn't have?\n\nIf you later send this file to a Liquid-Foot as a Full "
            "Dump, the blank records will overwrite what's on the unit. To keep the unit's own "
            "IA switches, pull them with All From Device instead.",
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
        )
        if resp != QMessageBox.Yes:
            return
        added = add_missing(self._dump, BLANKABLE_TYPES)
        if added:
            self._reload_tabs()
            self._mark_dirty()
        self.statusBar().showMessage(f"Added {added} blank records", 6000)

    def export_mappings(self) -> None:
        if self._dump is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Mappings", "", "Text Files (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
                fh.write(self.mappings_text())
        except OSError as e:
            QMessageBox.critical(self, "Export failed", str(e))

    def mappings_text(self) -> str:
        """Numbered name lists, in the layout of the original's Export Mappings."""
        blocks = []
        for title, type_ in (("PRESETS", 1), ("SONGS", 2), ("SETLISTS", 5)):
            frames = sorted(self._dump.by_type(type_), key=lambda f: f.rec_num)
            rows = [f"{f.rec_num + 1}   {wrap(f).name}" for f in frames]
            blocks.append("\n".join([title, "-" * len(title), *rows]) + "\n")
        named = [f"{n + 1}   {self.ia_names.get(n)}" for n in range(64) if self.ia_names.get(n)]
        if named:  # the only written record of these outside this computer
            blocks.append("\n".join(["IA SWITCHES", "-----------", *named]) + "\n")
        return "\n\n".join(blocks)

    def load_dump(self, dump: Dump) -> None:
        self._dump = dump
        for _title, attr in TAB_ORDER:
            getattr(self, attr).set_dump(dump)
        self.tabs.setEnabled(True)
        self._push_device_names()

    def _push_ia_names(self) -> None:
        self.preset_tab.ia_states.set_names(self.ia_names)
        self.global_tab.set_ia_names(self.ia_names)

    def _push_device_names(self) -> None:
        names = self.global_tab.device_names_list()
        offsets = self.global_tab.preset_offsets()
        for tab_attr, grid_attrs in MIDI_GRID_TABS.items():
            tab = getattr(self, tab_attr)
            for grid_attr in grid_attrs:
                getattr(tab, grid_attr).set_device_names(names, offsets)
        self.global_tab.expression.set_device_names(names)

    def save_file(self) -> None:
        if self._dump is None:
            return
        if self._path is None:
            self.save_file_as()
            return
        try:
            self._dump.save(self._path)
        except OSError as e:
            QMessageBox.critical(self, "Save failed", str(e))
            return
        self._dirty = False
        self._update_title()

    def save_file_as(self) -> None:
        if self._dump is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save .syx", "", "Sysex Files (*.syx)")
        if not path:
            return
        try:
            self._dump.save(path)
        except OSError as e:
            QMessageBox.critical(self, "Save failed", str(e))
            return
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

    def _set_midi_chip(self, connected: bool, text: str) -> None:
        self.midi_chip.setText(text)
        if connected:
            self.midi_chip.setStyleSheet(
                "background:#1f5c2a; color:#a8f0b0; font-weight:800; padding:4px 10px; "
                "border-radius:4px;"
            )
        else:
            self.midi_chip.setStyleSheet(
                "background:#5c1f1f; color:#f0a8a0; font-weight:800; padding:4px 10px; "
                "border-radius:4px;"
            )

    def _on_connect_requested(self, out_name: str, in_name: str) -> None:
        self.device_panel.set_connecting()
        self._set_midi_chip(False, "CONNECTING...")
        self._settings.setValue("midi/out", out_name)
        self._settings.setValue("midi/in", in_name)

        def do_connect(**_progress):
            transport = MidiTransport(out_name, in_name)
            session = DeviceSession(transport)
            try:
                info = session.connect()
            except Exception:
                session.close()
                raise
            return session, info

        self._run_background(
            do_connect,
            on_ok=self._on_connected,
            on_fail=self._on_connect_failed,
        )

    def _on_connect_failed(self, msg: str) -> None:
        self.device_panel.set_disconnected(f"Connect failed: {msg}")
        self._set_midi_chip(False, "NOT CONNECTED")

    def _on_connected(self, result) -> None:
        session, info = result
        self._session = session
        model = "Junior" if info.is_jr else "Pro"
        self.device_panel.set_connected(f"{model} · fw {info.fw_major}.{info.fw_minor:02d}")
        self._set_midi_chip(True, "CONNECTED")
        self.modules_tab.set_device_info(info)

    def _on_disconnect_requested(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None
        self.device_panel.set_disconnected()
        self._set_midi_chip(False, "NOT CONNECTED")
        self.modules_tab.set_device_info(None)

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
        rec_num = frame.rec_num if frame is not None else 0
        try:
            new_frame = self._session.pull_record(tab.RECORD_TYPE, rec_num)
        except CommsError as e:
            QMessageBox.critical(self, "Read failed", str(e))
            return
        if self._dump is None:
            self.load_dump(Dump(frames=[new_frame]))
        else:
            self._dump.put(new_frame)
            self._reload_tabs()
        self._mark_dirty()

    def _send_global(self) -> None:
        if self._session is not None and self.global_tab.current_frame() is not None:
            resp = QMessageBox.question(
                self, "Send Global settings?",
                "This replaces all of the unit's global settings, including expression-pedal "
                "calibration. Only send settings that came from this same unit.",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
            )
            if resp != QMessageBox.Yes:
                return
        self._on_transfer(self.global_tab, "to")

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
            fn = lambda **kw: self._session.pull_type(record_type, list(range(count)), **kw)
        else:
            if self._dump is None:
                QMessageBox.warning(self, "Nothing to send", "Open or pull a dump first.")
                return
            frames = list(self._dump.by_type(record_type))
            fn = lambda **kw: self._session.push_frames(frames, **kw)

        def on_ok(result):
            if pull:
                if self._dump is None:
                    self.load_dump(Dump(frames=list(result)))
                else:
                    for frame in result:
                        self._dump.put(frame)
                self._reload_tabs()
                self._mark_dirty()
                if self._session.missing:
                    QMessageBox.warning(
                        self, "Some records weren't read",
                        f"Couldn't read {self._missing_text()}. They keep what the open file had.",
                    )

        self._run_background(fn, on_ok=on_ok, on_fail=lambda msg: QMessageBox.critical(self, "Transfer failed", msg))

    # --- full dump ---------------------------------------------------------------------------

    def pull_full_dump(self) -> None:
        if self._session is None:
            QMessageBox.warning(self, "Not connected", "Connect to a device first.")
            return
        if not self._confirm_discard():
            return

        def on_ok(dump):
            if self._session.missing and QMessageBox.question(
                self, "Some records weren't read",
                f"Couldn't read {self._missing_text()}. Replace the open file with what was read?",
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
            ) != QMessageBox.Yes:
                return
            self.load_dump(dump)
            self._path = None  # it's the unit's contents now, not the file that was open
            self._mark_dirty()

        self._run_background(
            self._session.pull_full_dump, on_ok=on_ok,
            on_fail=lambda msg: QMessageBox.critical(
                self, "Full dump not read", f"{msg[:1].upper()}{msg[1:]}.\n\nThe open file hasn't been changed."),
        )

    def _missing_text(self) -> str:
        items = [f"{TYPE_NAMES[t]} {n + 1}" for t, n in self._session.missing]
        more = f" and {len(items) - 8} more" if len(items) > 8 else ""
        return ", ".join(items[:8]) + more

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
            lambda **kw: self._session.push_full_dump(self._dump, **kw),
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
        progress.setAutoReset(False)
        runner = TransferRunner(fn, parent=self)
        self._runner = runner

        def cleanup():
            progress.close()
            self._runner = None

        runner.ok.connect(lambda r: (cleanup(), on_ok(r)))
        runner.failed.connect(lambda msg: (cleanup(), on_fail(msg)))

        def show_progress(done, total, label):
            if self._runner is runner:  # ignore anything still queued after it finished
                progress.setMaximum(total)
                progress.setLabelText(f"{label} ({done}/{total})")
                progress.setValue(done)

        runner.progress.connect(show_progress)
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
