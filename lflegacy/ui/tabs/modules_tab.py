"""LIQUID-FOOT MODULES tab: read-only hardware/firmware detection, matching the original's
two checklists. Only "Firmware Detected" is backed by a confirmed field (Config.fw_ver_major/
minor); the individual module-detection bits (isBaseModule/isLiteExtensionCode/... in
Config.java) read from parts of the sysex payload we haven't mapped to our `values` offsets
with confidence -- see docs/JAR_DIVERGENCES.md. Rather than guess, those checkboxes stay
disabled and unchecked."""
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
    "Liquid Foot Pro Base Module",
    "Liquid Foot Lite Extender",
    "Extended Feature Set A",
    "Extended Feature Set B",
    "Extended Feature Set C",
)


class ModulesTab(QWidget):
    RECORD_TYPE = 4

    def __init__(self):
        super().__init__()
        self._config = None
        lay = QVBoxLayout(self)

        note = QLabel(
            "Detection reflects the loaded dump/connected device where confirmed. This "
            "editor has never been tested against real hardware; individual module-detection "
            "bits below are unverified and shown disabled -- see docs/JAR_DIVERGENCES.md."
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
        frames = dump.by_type(self.RECORD_TYPE)
        if not frames:
            self._config = None
            self.firmware_label.setText("Firmware Detected: —")
            return
        self._config = wrap(frames[0])
        c = self._config
        self.firmware_label.setText(f"Firmware Detected: Ver {c.fw_ver_major}.{c.fw_ver_minor:02d}")
