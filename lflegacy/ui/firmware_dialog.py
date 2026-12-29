"""Firmware loader dialog: every safety gate visible at once, adapted from the sibling
project's standalone `lffirmware` tool. The FLASH button only arms when the image passes the
(weak -- see docs/FIRMWARE_LOADER.md) structural checks, a MIDI port is chosen, every
checklist item is ticked, and the user has typed a confirmation phrase.

Unlike the LF+ loader, this one is embedded in the main editor rather than a standalone app,
per an explicit request to integrate it here "with caveats and warnings" -- so the warnings
carry the weight the missing standalone-app friction would otherwise have provided.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from .. import firmware as F
from ..comms import ports
from ..comms.transport import MidiOutputTransport

CONFIRM_PHRASE = "FLASH"

CHECKS = (
    "Computer MIDI OUT is cabled to the device MIDI IN (5-pin DIN, via a MIDI interface)",
    "Only ONE MIDI-In source is physically connected to the device (the manual warns that "
    "connecting two at once can damage the unit)",
    "The device's Sysex ID is set to 127 (required for firmware loading, per the manual)",
    "The device display shows it is waiting for firmware (Utility → Advanced MIDI / "
    "firmware-load mode)",
    "No other MIDI software is running on this computer",
    "I have a backup of my current presets/songs/setlists (File → Save)",
    "Laptop is on AC power; I will not touch anything until the device restarts",
    "I obtained this firmware file from a trustworthy source and believe it is genuine, "
    "correct-model Liquid Foot Pro/Junior firmware -- this tool cannot verify that for me",
)

TOP_WARNING = (
    "⚠ This can permanently damage (“brick”) your device. This editor has "
    "never been tested against real hardware, and no known-good firmware sample for this "
    "device family exists anywhere in the material it was built from -- so unlike the "
    "companion Liquid Foot+ firmware loader, there is no hash allowlist and no confirmed "
    "firmware header to check your file against. Read docs/FIRMWARE_LOADER.md before "
    "proceeding. Use entirely at your own risk."
)


class FirmwareLoaderDialog(QDialog):
    _progress = Signal(float, float)
    _finished = Signal(dict)
    _failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Firmware Loader (use at your own risk)")
        self.resize(700, 700)
        self.rep: F.ImageReport | None = None
        self._image: bytes | None = None
        self._busy = False

        root = QVBoxLayout(self)

        warn = QLabel(TOP_WARNING)
        warn.setWordWrap(True)
        warn.setStyleSheet("color:#e05a4e; font-weight:bold;")
        root.addWidget(warn)

        g1 = QGroupBox("1 — Firmware image (.syx)")
        v1 = QVBoxLayout(g1)
        row = QHBoxLayout()
        self.pick = QPushButton("Choose firmware file...")
        self.pick.clicked.connect(self.choose_file)
        row.addWidget(self.pick)
        row.addStretch(1)
        v1.addLayout(row)
        self.report = QTextEdit()
        self.report.setReadOnly(True)
        self.report.setFixedHeight(130)
        self.report.setStyleSheet("font-family: Menlo, 'Courier New', monospace; font-size: 11px;")
        v1.addWidget(self.report)
        self.override = QCheckBox(
            "I have independently verified this file is genuine Liquid Foot Pro/Junior "
            "firmware and accept full responsibility for flashing it"
        )
        self.override.setVisible(False)
        self.override.toggled.connect(self.rearm)
        v1.addWidget(self.override)
        root.addWidget(g1)

        g2 = QGroupBox("2 — MIDI port")
        v2 = QHBoxLayout(g2)
        v2.addWidget(QLabel("MIDI out:"))
        self.port = QComboBox()
        v2.addWidget(self.port, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_ports)
        v2.addWidget(refresh)
        root.addWidget(g2)

        rescue = QLabel(
            "Recovering a non-responsive unit? Both manuals document a power-up override "
            "that forces firmware-load mode directly: hold <b>S16</b> (Pro) or <b>S4</b> "
            "(Junior) while powering on, and keep holding until it passes its startup tests. "
            "See docs/FIRMWARE_LOADER.md for the full rescue-mode writeup."
        )
        rescue.setWordWrap(True)
        rescue.setStyleSheet("color:#9aa4ad; font-size:11px;")
        root.addWidget(rescue)

        g3 = QGroupBox("3 — Final checks")
        v3 = QVBoxLayout(g3)
        self.checks: list[QCheckBox] = []
        for text in CHECKS:
            cb = QCheckBox(text)
            cb.toggled.connect(self.rearm)
            self.checks.append(cb)
            v3.addWidget(cb)
        rowc = QHBoxLayout()
        rowc.addWidget(QLabel(f'Type "{CONFIRM_PHRASE}" to arm the button:'))
        self.confirm = QLineEdit()
        self.confirm.textChanged.connect(self.rearm)
        rowc.addWidget(self.confirm)
        v3.addLayout(rowc)
        root.addWidget(g3)

        self.flash = QPushButton("FLASH FIRMWARE")
        self.flash.setEnabled(False)
        self.flash.setStyleSheet(
            "QPushButton:enabled { background:#7a1f1f; color:white; font-weight:bold; padding:8px; }"
        )
        self.flash.clicked.connect(self.do_flash)
        root.addWidget(self.flash)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        root.addWidget(self.bar)
        self.status = QLabel("Pick a firmware file to begin.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self._progress.connect(self._on_progress)
        self._finished.connect(self._on_finished)
        self._failed.connect(self._on_failed)
        self.refresh_ports()

    def refresh_ports(self) -> None:
        cur = self.port.currentText()
        self.port.clear()
        _ins, outs = ports.find_midi_ports()
        names = [p.name for p in outs]
        self.port.addItems(names)
        if cur in names:
            self.port.setCurrentText(cur)
        self.rearm()

    def choose_file(self) -> None:
        path, _f = QFileDialog.getOpenFileName(self, "Firmware image", "", "Sysex (*.syx);;All Files (*)")
        if not path:
            return
        self.rep = F.validate_image(path)
        self._image = None
        if self.rep.is_plausible:
            try:
                self._image = open(path, "rb").read()
            except OSError as exc:
                self.rep.errors.append(f"cannot re-read file: {exc}")
        self.report.setPlainText(F.describe(self.rep))
        self.override.setVisible(self.rep.is_plausible)
        self.override.setChecked(False)
        self.rearm()

    def rearm(self, *_args) -> None:
        r = self.rep
        ok = (
            r is not None
            and r.is_plausible
            and self.override.isChecked()
            and self._image is not None
            and bool(self.port.currentText())
            and all(c.isChecked() for c in self.checks)
            and self.confirm.text().strip() == CONFIRM_PHRASE
            and not self._busy
        )
        self.flash.setEnabled(ok)

    def do_flash(self) -> None:
        est = F.estimate_seconds(len(self._image))
        resp = QMessageBox.warning(
            self,
            "Last chance",
            f"Send this firmware file ({len(self._image):,} bytes, ~{est:.0f}s)?\n\n"
            "This tool cannot confirm the file is genuine or correct for your device. "
            "Do NOT power off, unplug, or press any buttons until the device restarts.",
            QMessageBox.Cancel | QMessageBox.Yes,
            QMessageBox.Cancel,
        )
        if resp != QMessageBox.Yes:
            return

        self._busy = True
        self.rearm()
        self.status.setText("Connecting...")
        port_name = self.port.currentText()
        image = self._image
        rep = self.rep

        def worker():
            transport = None
            log = None
            try:
                transport = MidiOutputTransport(port_name)
                log = F.SessionLog()
                result = F.send_firmware(
                    transport, image, rep, log,
                    on_progress=lambda e, t: self._progress.emit(e, t),
                )
                self._finished.emit(result)
            except Exception as exc:  # noqa: BLE001 -- surface any failure to the UI thread
                self._failed.emit(str(exc))
            finally:
                if log is not None:
                    log.close()
                if transport is not None:
                    transport.close()

        threading.Thread(target=worker, daemon=True).start()

    def _on_progress(self, elapsed: float, estimated: float) -> None:
        pct = min(99, int(100 * elapsed / estimated)) if estimated > 0 else 0
        self.bar.setValue(pct)
        self.status.setText(f"Sending... {elapsed:.0f}s elapsed (~{estimated:.0f}s estimated)")

    def _on_finished(self, result: dict) -> None:
        self._busy = False
        self.bar.setValue(100)
        self.status.setText(
            f"Send complete after {result['seconds']:.0f}s. Log: {result['log']}\n"
            "Watch the device now -- it should program itself and restart."
        )
        self.rearm()

    def _on_failed(self, message: str) -> None:
        self._busy = False
        self.status.setText(f"FAILED: {message}")
        QMessageBox.critical(self, "Send failed", message)
        self.rearm()
