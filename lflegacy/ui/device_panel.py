"""Device connection dock: MIDI port pickers, Connect button, status chip, and the one
user-facing timing knob (inter-record delay, matching GlobalConfig.Delay_Save_Pause)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from ..comms import ports
from ..comms.protocol import Timing


class DevicePanel(QWidget):
    """Emits `connect_requested(out_name, in_name)` when the user clicks Connect; the
    MainWindow owns the actual DeviceSession and reports back via `set_status`."""

    connect_requested = Signal(str, str)
    disconnect_requested = Signal()
    delay_changed = Signal(float)

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)

        lay.addWidget(QLabel("MIDI Out"))
        self.out_box = QComboBox()
        self.out_box.setMinimumWidth(160)
        lay.addWidget(self.out_box)

        lay.addWidget(QLabel("MIDI In"))
        self.in_box = QComboBox()
        self.in_box.setMinimumWidth(160)
        lay.addWidget(self.in_box)

        self.refresh_btn = QPushButton("Refresh Ports")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        lay.addWidget(self.refresh_btn)

        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("xfer")
        self.connect_btn.clicked.connect(self._on_connect_clicked)
        lay.addWidget(self.connect_btn)

        lay.addWidget(QLabel("Inter-record delay (ms)"))
        self.delay_box = QDoubleSpinBox()
        self.delay_box.setRange(0, 200)
        self.delay_box.setSingleStep(5)
        self.delay_box.setValue(Timing().inter_record_delay * 1000)
        self.delay_box.valueChanged.connect(lambda ms: self.delay_changed.emit(ms / 1000))
        lay.addWidget(self.delay_box)

        lay.addStretch(1)
        self.status = QLabel("Not connected")
        self.status.setObjectName("status")
        lay.addWidget(self.status)

        self._connected = False
        self.refresh_ports()

    def refresh_ports(self) -> None:
        ins, outs = ports.find_midi_ports()
        self.out_box.clear()
        self.out_box.addItems([p.name for p in outs])
        self.in_box.clear()
        self.in_box.addItems([p.name for p in ins])

    def _on_connect_clicked(self) -> None:
        if self._connected:
            self.disconnect_requested.emit()
            return
        out_name = self.out_box.currentText()
        in_name = self.in_box.currentText()
        if not out_name or not in_name:
            self.status.setText("Select MIDI in/out ports first")
            return
        self.connect_requested.emit(out_name, in_name)

    def set_connecting(self) -> None:
        self.status.setText("Connecting...")
        self.connect_btn.setEnabled(False)

    def set_connected(self, label: str) -> None:
        self._connected = True
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Disconnect")
        self.status.setText(label)

    def set_disconnected(self, reason: str = "Not connected") -> None:
        self._connected = False
        self.connect_btn.setEnabled(True)
        self.connect_btn.setText("Connect")
        self.status.setText(reason)
