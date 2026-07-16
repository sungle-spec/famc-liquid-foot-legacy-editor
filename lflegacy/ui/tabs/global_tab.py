"""GLOBAL tab: the single Config record (device-wide settings), regrouped to match the
original's "Foot Controller Global Parameters" / device names / expression-pedal layout."""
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

from ...model import wrap
from ...model.constants import EXPRESSION_CMD_NAMES, EXPRESSION_MODES, TUNER_SOURCES

_RESERVED_PERSONALITIES = (
    ("LIQTRKS", "Liquid Tracks"),
    ("L-IPOD", "Liquid Pod"),
    ("AXE-FX", "Fractal Audio"),
    ("LINEPOD", "Line 6 POD"),
    ("ECLIPSE", "Eclipse"),
    ("G-MAJOR", "TC Electronics"),
)


class GlobalTab(QWidget):
    dirty = Signal()
    RECORD_TYPE = 4

    def __init__(self):
        super().__init__()
        self._dump = None
        self._config = None
        self._loading = False
        lay = QVBoxLayout(self)

        params = QGroupBox("Foot Controller Global Parameters")
        params.setObjectName("section")
        pg = QGridLayout(params)
        pg.addWidget(QLabel("Preset Button Mode"), 0, 0)
        self.preset_select = QComboBox()
        self.preset_select.addItems(["6", "12"])
        self.preset_select.currentIndexChanged.connect(
            lambda i: self._set("preset_select", 6 if i == 0 else 12)
        )
        pg.addWidget(self.preset_select, 0, 1)
        note = QLabel("Default Switch Layout")
        note.setObjectName("sectionNote")
        pg.addWidget(note, 0, 2, 1, 2)

        pg.addWidget(QLabel("MIDI Receive Channel (0-15)"), 1, 0)
        self.midi_channel = QSpinBox()
        self.midi_channel.setRange(0, 15)
        self.midi_channel.valueChanged.connect(lambda v: self._set("midi_receive_channel", v))
        pg.addWidget(self.midi_channel, 1, 1)
        pg.addWidget(QLabel("MIDI Sysex Number (0-255, 127=default)"), 1, 2)
        self.sysex_id = QSpinBox()
        self.sysex_id.setRange(0, 255)
        self.sysex_id.valueChanged.connect(lambda v: self._set("sysex_id", v))
        pg.addWidget(self.sysex_id, 1, 3)

        self.midi_receive_cmds = QCheckBox("MIDI Receive Cmds  ENABLE")
        self.midi_receive_cmds.toggled.connect(lambda v: self._set("process_midi_cmds", v))
        pg.addWidget(self.midi_receive_cmds, 2, 0, 1, 2)
        self.reprocess_presets = QCheckBox("Re-process Presets  ENABLE")
        self.reprocess_presets.toggled.connect(lambda v: self._set("reprocess_preset", v))
        pg.addWidget(self.reprocess_presets, 2, 2, 1, 2)

        pg.addWidget(QLabel("Button Scroll Speed"), 3, 0)
        self.button_delay = QSpinBox()
        self.button_delay.setRange(0, 250)
        self.button_delay.valueChanged.connect(lambda v: self._set("button_delay", v))
        pg.addWidget(self.button_delay, 3, 1)
        self.firmware_loaded = QLabel("Firmware Loaded: —")
        self.firmware_loaded.setObjectName("h")
        pg.addWidget(self.firmware_loaded, 3, 2, 1, 2)
        lay.addWidget(params)

        names = QGroupBox("MIDI Device Names")
        names.setObjectName("section")
        ng = QGridLayout(names)
        self.device_names: list[QLineEdit] = []
        for ch in range(1, 17):
            row, col = (ch - 1) % 8, (ch - 1) // 8
            ng.addWidget(QLabel(f"MIDI Device {ch} Name"), row, col * 2)
            edit = QLineEdit()
            edit.setMaxLength(7)
            edit.editingFinished.connect(lambda c=ch: self._set_device_name(c))
            self.device_names.append(edit)
            ng.addWidget(edit, row, col * 2 + 1)

        reserved = QGroupBox("Reserved Personality Names")
        reserved.setObjectName("section")
        rg = QGridLayout(reserved)
        for i, (code, meaning) in enumerate(_RESERVED_PERSONALITIES):
            rg.addWidget(QLabel(code), i, 0)
            rg.addWidget(QLabel(meaning), i, 1)
        names_row = QGridLayout()
        names_row.addWidget(names, 0, 0)
        names_row.addWidget(reserved, 0, 1)
        lay.addLayout(names_row)

        offsets = QGroupBox("MIDI Channel Preset Displ. Offset (checked = 1)")
        offsets.setObjectName("section")
        og = QGridLayout(offsets)
        self.offset_boxes: list[QCheckBox] = []
        for ch in range(1, 17):
            cb = QCheckBox(str(ch))
            cb.toggled.connect(lambda v, c=ch: self._set_offset(c, v))
            self.offset_boxes.append(cb)
            og.addWidget(cb, (ch - 1) // 8, (ch - 1) % 8)
        lay.addWidget(offsets)

        exp = QGroupBox("Global Expression Pedal Config")
        exp.setObjectName("section")
        eg = QGridLayout(exp)
        for col, h in enumerate(("Pedal", "Command", "Midi Chan", "CC #", "Type")):
            eg.addWidget(QLabel(h), 0, col)
        self.exp_rows: list[dict] = []
        for p in range(4):
            eg.addWidget(QLabel(f"Pedal {p + 1}"), p + 1, 0)
            cmd = QComboBox()
            cmd.addItems(EXPRESSION_CMD_NAMES)
            chan = QSpinBox()
            chan.setRange(0, 16)
            cc = QSpinBox()
            cc.setRange(0, 127)
            etype = QComboBox()
            etype.addItems(EXPRESSION_MODES[:3])
            for col, w in enumerate((cmd, chan, cc, etype), start=1):
                eg.addWidget(w, p + 1, col)
            self.exp_rows.append({"cmd": cmd, "chan": chan, "cc": cc, "type": etype})
            cmd.currentIndexChanged.connect(lambda v, i=p: self._set_exp(i, "cmd", v))
            chan.valueChanged.connect(lambda v, i=p: self._set_exp(i, "chan", v))
            cc.valueChanged.connect(lambda v, i=p: self._set_exp(i, "cc", v))
            etype.currentIndexChanged.connect(lambda v, i=p: self._set_exp(i, "type", v))
        note2 = QLabel(
            "Per-point SPLIT 25/50/75/100% calibration (as shown in the original editor) is "
            "not exposed here -- its wire offsets haven't been confirmed against a real "
            "device or dump."
        )
        note2.setObjectName("sectionNote")
        note2.setWordWrap(True)
        eg.addWidget(note2, 5, 0, 1, 5)
        lay.addWidget(exp)

        extra = QGroupBox("Additional Settings")
        extra.setObjectName("section")
        xg = QGridLayout(extra)
        xg.addWidget(QLabel("LCD Contrast (0-55)"), 0, 0)
        self.lcd_contrast = QSpinBox()
        self.lcd_contrast.setRange(0, 55)
        self.lcd_contrast.valueChanged.connect(lambda v: self._set("lcd_contrast", v))
        xg.addWidget(self.lcd_contrast, 0, 1)
        xg.addWidget(QLabel("Tuner Source"), 0, 2)
        self.tuner_source = QComboBox()
        self.tuner_source.addItems(TUNER_SOURCES)
        self.tuner_source.currentIndexChanged.connect(lambda i: self._set("tuner_data_source", i))
        xg.addWidget(self.tuner_source, 0, 3)
        xg.addWidget(QLabel("Sync Mode (0-3)"), 1, 0)
        self.sync_mode = QSpinBox()
        self.sync_mode.setRange(0, 3)
        self.sync_mode.valueChanged.connect(lambda v: self._set("sync_mode", v))
        xg.addWidget(self.sync_mode, 1, 1)
        xg.addWidget(QLabel("Sync ID (0-20)"), 1, 2)
        self.sync_id = QSpinBox()
        self.sync_id.setRange(0, 20)
        self.sync_id.valueChanged.connect(lambda v: self._set("sync_id", v))
        xg.addWidget(self.sync_id, 1, 3)
        xg.addWidget(QLabel("Tap Tempo CC #"), 2, 0)
        self.tap_tempo_cc = QSpinBox()
        self.tap_tempo_cc.setRange(0, 127)
        self.tap_tempo_cc.valueChanged.connect(lambda v: self._set("tap_tempo_cc", v))
        xg.addWidget(self.tap_tempo_cc, 2, 1)
        self.midi_thru = QCheckBox("MIDI Thru")
        self.midi_thru.toggled.connect(lambda v: self._set("midi_thru", v))
        xg.addWidget(self.midi_thru, 3, 0)
        self.show_off_red = QCheckBox("Show OFF as Red")
        self.show_off_red.toggled.connect(lambda v: self._set("show_off_as_red", v))
        xg.addWidget(self.show_off_red, 3, 1)
        self.global_ia_mode = QCheckBox("Global IA Mode")
        self.global_ia_mode.toggled.connect(lambda v: self._set("global_ia_mode", v))
        xg.addWidget(self.global_ia_mode, 3, 2)
        self.block_off_ia = QCheckBox("Block OFF IA Switches")
        self.block_off_ia.toggled.connect(lambda v: self._set("block_off_ia_switches", v))
        xg.addWidget(self.block_off_ia, 3, 3)
        self.song_mode_arm = QCheckBox("Song Mode Arm")
        self.song_mode_arm.toggled.connect(lambda v: self._set("song_mode_arm", v))
        xg.addWidget(self.song_mode_arm, 4, 0)
        self.force_ia_resend = QCheckBox("Force IA Resend")
        self.force_ia_resend.toggled.connect(lambda v: self._set("force_ia_resend", v))
        xg.addWidget(self.force_ia_resend, 4, 1)
        lay.addWidget(extra)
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
        self.preset_select.setCurrentIndex(0 if c.preset_select == 6 else 1)
        self.midi_channel.setValue(c.midi_receive_channel)
        self.sysex_id.setValue(c.sysex_id)
        self.midi_receive_cmds.setChecked(c.process_midi_cmds)
        self.reprocess_presets.setChecked(c.reprocess_preset)
        self.button_delay.setValue(c.button_delay)
        self.firmware_loaded.setText(f"Firmware Loaded: Ver {c.fw_ver_major}.{c.fw_ver_minor:02d}")
        for ch, edit in enumerate(self.device_names, start=1):
            edit.setText(c.midi_device_name(ch).strip())
        for ch, cb in enumerate(self.offset_boxes, start=1):
            cb.blockSignals(True)
            cb.setChecked(c.midi_chan_pc_offset(ch))
            cb.blockSignals(False)
        for p, row in enumerate(self.exp_rows):
            row["cmd"].setCurrentIndex(c.expression_cmd(p))
            row["chan"].setValue(c.expression_chan(p))
            row["cc"].setValue(c.expression_cc(p))
            row["type"].setCurrentIndex(min(c.exp_type(p), 2))
        self.lcd_contrast.setValue(c.lcd_contrast)
        self.tuner_source.setCurrentIndex(min(c.tuner_data_source, len(TUNER_SOURCES) - 1))
        self.sync_mode.setValue(c.sync_mode)
        self.sync_id.setValue(c.sync_id)
        self.tap_tempo_cc.setValue(c.tap_tempo_cc)
        self.midi_thru.setChecked(c.midi_thru)
        self.show_off_red.setChecked(c.show_off_as_red)
        self.global_ia_mode.setChecked(c.global_ia_mode)
        self.block_off_ia.setChecked(c.block_off_ia_switches)
        self.song_mode_arm.setChecked(c.song_mode_arm)
        self.force_ia_resend.setChecked(c.force_ia_resend)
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

    def _set_offset(self, channel: int, v: bool) -> None:
        if self._loading or self._config is None:
            return
        self._config.set_midi_chan_pc_offset(channel, v)
        self.dirty.emit()

    def _set_exp(self, pedal: int, field: str, v: int) -> None:
        if self._loading or self._config is None:
            return
        if field == "cmd":
            self._config.set_expression_cmd(pedal, v)
        elif field == "chan":
            self._config.set_expression_chan(pedal, v)
        elif field == "cc":
            self._config.set_expression_cc(pedal, v)
        elif field == "type":
            self._config.set_exp_type(pedal, v)
        self.dirty.emit()

    def device_names_list(self) -> list[str]:
        """The 16 configured MIDI device names, for MidiGrid.set_device_names()."""
        return [e.text() for e in self.device_names]
