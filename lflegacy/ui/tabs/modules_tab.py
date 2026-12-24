"""LIQUID-FOOT MODULES tab: read-only, matching the original's two checklists.

The original fills this from the device's *connection-test reply*, not from any saved record
(Config.java SetHardwareConfigSysex), so it only means something while connected. It reads three
flags: base module, Lite extender, feature set A. Sets B/C are hard-coded "no" and the add-on
boxes are never wired to anything in editor v1.10, so they stay unticked here too."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...model import wrap

_ADDON_MODULES = (
    "IA Button Module (12 Button)",
    "IA Button Module (16 Button)",
    "Expression Pedal",
    "I-POD Module",
    "Network Communication",
    "Battery Pack",
    "Guitar Tuner",
    "Wireless Communicator",
    "Backing Track Controller",
)

_INTERNAL_FUNCTIONS = (
    "Liquid Foot Base Module",
    "Liquid Foot Lite Extender",
    "Extended Feature Set A",
    "Extended Feature Set B",
    "Extended Feature Set C",
)


class ModulesTab(QWidget):
    RECORD_TYPE = 4

    def __init__(self):
        super().__init__()
        self._info = None
        self._config_version = None
        lay = QVBoxLayout(self)

        note = QLabel(
            "Read from the device when you connect; it isn't stored in backup files. The original "
            "editor never implemented detection for the add-on modules or Feature Sets B and C, "
            "so those can't be shown either."
        )
        note.setObjectName("sectionNote")
        note.setWordWrap(True)
        lay.addWidget(note)

        row = QHBoxLayout()

        addon = QGroupBox("Add-on Modules Detected")
        addon.setObjectName("section")
        ag = QGridLayout(addon)
        self.addon_boxes: list[QCheckBox] = []
        for i, label in enumerate(_ADDON_MODULES):
            cb = QCheckBox(label)
            cb.setEnabled(False)
            self.addon_boxes.append(cb)
            ag.addWidget(cb, i, 0)
        row.addWidget(addon)

        internal = QGroupBox("Internal Function Detection")
        internal.setObjectName("section")
        ig = QGridLayout(internal)
        self.internal_boxes: list[QCheckBox] = []
        for i, label in enumerate(_INTERNAL_FUNCTIONS):
            cb = QCheckBox(label)
            cb.setEnabled(False)
            self.internal_boxes.append(cb)
            ig.addWidget(cb, i, 0)
        row.addWidget(internal)

        lay.addLayout(row)

        self.firmware_label = QLabel("Firmware Detected: —")
        self.firmware_label.setObjectName("h")
        lay.addWidget(self.firmware_label)
        lay.addStretch(1)

    def set_dump(self, dump) -> None:
        self._config_version = None
        for frame in dump.by_type(self.RECORD_TYPE):
            c = wrap(frame)
            self._config_version = (c.fw_ver_major, c.fw_ver_minor)
        self._show_firmware()

    def set_device_info(self, info) -> None:
        """`info` is a comms DeviceInfo, or None once disconnected."""
        self._info = info
        flags = (
            (info.has_base_module, info.has_lite_extender, info.has_feature_set_a)
            if info is not None else (False, False, False)
        )
        for box, on in zip(self.internal_boxes, flags):
            box.setChecked(on)
        self._show_firmware()

    def _show_firmware(self) -> None:
        if self._info is not None:
            model = "Liquid-Foot Jr." if self._info.is_jr else "Liquid-Foot Pro"
            text = f"Ver {self._info.fw_major}.{self._info.fw_minor:02d} ({model})"
        elif self._config_version and any(self._config_version):
            text = "Ver {}.{:02d} (from the open file)".format(*self._config_version)
        else:
            text = "NONE DETECTED"
        self.firmware_label.setText(f"Firmware Detected: {text}")
