"""GLOBAL tab: the single Config record (device-wide settings)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...model.constants import TUNER_SOURCES
from ...model import wrap


class GlobalTab(QWidget):
    dirty = Signal()
    RECORD_TYPE = 4

    def __init__(self):
        super().__init__()
        self._dump = None
        self._config = None
        self._loading = False
        lay = QVBoxLayout(self)

        ident = QGroupBox("Identity / MIDI")
        ident.setObjectName("section")
        ig = QGridLayout(ident)
        ig.addWidget(QLabel("Sysex ID (0-255, 127=default)"), 0, 0)
        self.sysex_id = QSpinBox()
        self.sysex_id.setRange(0, 255)
        self.sysex_id.valueChanged.connect(lambda v: self._set("sysex_id", v))
        ig.addWidget(self.sysex_id, 0, 1)
        ig.addWidget(QLabel("MIDI Receive Channel (0-15)"), 0, 2)
        self.midi_channel = QSpinBox()
        self.midi_channel.setRange(0, 15)
        self.midi_channel.valueChanged.connect(lambda v: self._set("midi_receive_channel", v))
        ig.addWidget(self.midi_channel, 0, 3)
        self.midi_thru = QCheckBox("MIDI Thru")
        self.midi_thru.toggled.connect(lambda v: self._set("midi_thru", v))
        ig.addWidget(self.midi_thru, 1, 0)
        lay.addWidget(ident)

        disp = QGroupBox("Display / Behaviour")
        disp.setObjectName("section")
        dg = QGridLayout(disp)
        dg.addWidget(QLabel("Button Delay (0-250 ms)"), 0, 0)
        self.button_delay = QSpinBox()
        self.button_delay.setRange(0, 250)
        self.button_delay.valueChanged.connect(lambda v: self._set("button_delay", v))
        dg.addWidget(self.button_delay, 0, 1)
        dg.addWidget(QLabel("LCD Contrast (0-55)"), 0, 2)
        self.lcd_contrast = QSpinBox()
        self.lcd_contrast.setRange(0, 55)
        self.lcd_contrast.valueChanged.connect(lambda v: self._set("lcd_contrast", v))
        dg.addWidget(self.lcd_contrast, 0, 3)
        dg.addWidget(QLabel("Preset Button Mode"), 1, 0)
        self.preset_select = QComboBox()
        self.preset_select.addItems(["6", "12"])
        self.preset_select.currentIndexChanged.connect(
            lambda i: self._set("preset_select", 6 if i == 0 else 12)
        )
        dg.addWidget(self.preset_select, 1, 1)
        dg.addWidget(QLabel("Tuner Source"), 1, 2)
        self.tuner_source = QComboBox()
        self.tuner_source.addItems(TUNER_SOURCES)
        self.tuner_source.currentIndexChanged.connect(lambda i: self._set("tuner_data_source", i))
        dg.addWidget(self.tuner_source, 1, 3)
        self.show_off_red = QCheckBox("Show OFF as Red")
        self.show_off_red.toggled.connect(lambda v: self._set("show_off_as_red", v))
        dg.addWidget(self.show_off_red, 2, 0)
        self.global_ia_mode = QCheckBox("Global IA Mode")
        self.global_ia_mode.toggled.connect(lambda v: self._set("global_ia_mode", v))
        dg.addWidget(self.global_ia_mode, 2, 1)
        self.block_off_ia = QCheckBox("Block OFF IA Switches")
        self.block_off_ia.toggled.connect(lambda v: self._set("block_off_ia_switches", v))
        dg.addWidget(self.block_off_ia, 2, 2)
        self.song_mode_arm = QCheckBox("Song Mode Arm")
        self.song_mode_arm.toggled.connect(lambda v: self._set("song_mode_arm", v))
        dg.addWidget(self.song_mode_arm, 3, 0)
        self.force_ia_resend = QCheckBox("Force IA Resend")
        self.force_ia_resend.toggled.connect(lambda v: self._set("force_ia_resend", v))
        dg.addWidget(self.force_ia_resend, 3, 1)
        lay.addWidget(disp)

        sync = QGroupBox("Sync / Tap Tempo")
        sync.setObjectName("section")
        syg = QGridLayout(sync)
        syg.addWidget(QLabel("Sync Mode (0-3)"), 0, 0)
        self.sync_mode = QSpinBox()
        self.sync_mode.setRange(0, 3)
        self.sync_mode.valueChanged.connect(lambda v: self._set("sync_mode", v))
        syg.addWidget(self.sync_mode, 0, 1)
        syg.addWidget(QLabel("Sync ID (0-20)"), 0, 2)
        self.sync_id = QSpinBox()
        self.sync_id.setRange(0, 20)
        self.sync_id.valueChanged.connect(lambda v: self._set("sync_id", v))
        syg.addWidget(self.sync_id, 0, 3)
        syg.addWidget(QLabel("Tap Tempo CC #"), 1, 0)
        self.tap_tempo_cc = QSpinBox()
        self.tap_tempo_cc.setRange(0, 127)
        self.tap_tempo_cc.valueChanged.connect(lambda v: self._set("tap_tempo_cc", v))
        syg.addWidget(self.tap_tempo_cc, 1, 1)
        lay.addWidget(sync)

        devices = QGroupBox("MIDI Device Names (16 channels)")
        devices.setObjectName("section")
        devg = QGridLayout(devices)
        self.device_names: list[QLineEdit] = []
        for ch in range(1, 17):
            row, col = (ch - 1) // 4, (ch - 1) % 4
            devg.addWidget(QLabel(f"Ch {ch}"), row, col * 2)
            edit = QLineEdit()
            edit.setMaxLength(7)
            edit.editingFinished.connect(lambda c=ch: self._set_device_name(c))
            self.device_names.append(edit)
            devg.addWidget(edit, row, col * 2 + 1)
        lay.addWidget(devices)
        lay.addStretch(1)

    def set_dump(self, dump) -> None:
        self._dump = dump
        frames = dump.by_type(self.RECORD_TYPE)
        if not frames:
            self._config = None
            self.setEnabled(False)
            return
        self.setEnabled(True)
        self._config = wrap(frames[0])
        self._loading = True
        c = self._config
        self.sysex_id.setValue(c.sysex_id)
        self.midi_channel.setValue(c.midi_receive_channel)
        self.midi_thru.setChecked(c.midi_thru)
        self.button_delay.setValue(c.button_delay)
        self.lcd_contrast.setValue(c.lcd_contrast)
        self.preset_select.setCurrentIndex(0 if c.preset_select == 6 else 1)
        self.tuner_source.setCurrentIndex(min(c.tuner_data_source, len(TUNER_SOURCES) - 1))
        self.show_off_red.setChecked(c.show_off_as_red)
        self.global_ia_mode.setChecked(c.global_ia_mode)
        self.block_off_ia.setChecked(c.block_off_ia_switches)
        self.song_mode_arm.setChecked(c.song_mode_arm)
        self.force_ia_resend.setChecked(c.force_ia_resend)
        self.sync_mode.setValue(c.sync_mode)
        self.sync_id.setValue(c.sync_id)
        self.tap_tempo_cc.setValue(c.tap_tempo_cc)
        for ch, edit in enumerate(self.device_names, start=1):
            edit.setText(c.midi_device_name(ch).strip())
        self._loading = False

    def _set(self, attr: str, value) -> None:
        if self._loading or self._config is None:
            return
        setattr(self._config, attr, value)
        self.dirty.emit()

    def _set_device_name(self, channel: int) -> None:
        if self._loading or self._config is None:
            return
        text = self.device_names[channel - 1].text()
        self._config.set_midi_device_name(channel, text)
        self.dirty.emit()
