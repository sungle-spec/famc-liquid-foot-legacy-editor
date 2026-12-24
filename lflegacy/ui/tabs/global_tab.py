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
from ...model.constants import IA_HOLD_TYPES, JR_STARTUP_MODES, SYNC_MODES, TUNER_SOURCES
from ..expression_panel import ExpressionPanel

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

        self.missing_note = QLabel(
            "This file has no Global settings. Connect and use From Liquid-Foot > Global Settings. "
            "They can't be created blank, because they include your pedals' calibration."
        )
        self.missing_note.setObjectName("sectionNote")
        self.missing_note.setWordWrap(True)
        self.missing_note.hide()
        lay.addWidget(self.missing_note)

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

        pg.addWidget(QLabel("MIDI Receive Channel"), 1, 0)
        self.midi_channel = QSpinBox()
        self.midi_channel.setRange(1, 16)
        self.midi_channel.valueChanged.connect(lambda v: self._set("midi_receive_channel", v - 1))
        pg.addWidget(self.midi_channel, 1, 1)
        pg.addWidget(QLabel("MIDI Sysex ID (127=default)"), 1, 2)
        self.sysex_id = QSpinBox()
        self.sysex_id.setRange(0, 127)
        self.sysex_id.valueChanged.connect(lambda v: self._set("sysex_id", v))
        pg.addWidget(self.sysex_id, 1, 3)

        self.midi_receive_cmds = QCheckBox("Receive MIDI Cmds")
        self.midi_receive_cmds.setToolTip(
            "Allow incoming Program Change, Button Change and other sequencer commands to be "
            "processed by Liquid Foot"
        )
        self.midi_receive_cmds.toggled.connect(lambda v: self._set("process_midi_cmds", v))
        pg.addWidget(self.midi_receive_cmds, 2, 0, 1, 2)
        self.reprocess_presets = QCheckBox("Re-Process Presets")
        self.reprocess_presets.setToolTip(
            "Allow presets to re-process their commands on multiple presses"
        )
        self.reprocess_presets.toggled.connect(lambda v: self._set("reprocess_preset", v))
        pg.addWidget(self.reprocess_presets, 2, 2, 1, 2)

        pg.addWidget(QLabel("Button Scroll Speed"), 3, 0)
        self.button_delay = QSpinBox()
        self.button_delay.setRange(30, 250)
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

        self.expression = ExpressionPanel("Expression Pedal Setup", types=True)
        self.expression.changed.connect(self._on_expression)
        lay.addWidget(self.expression)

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
        self.tuner_source.currentIndexChanged.connect(lambda i: i >= 0 and self._set("tuner_data_source", i))
        xg.addWidget(self.tuner_source, 0, 3)
        self.sync_mode = self._combo(xg, 1, 0, "Sync Mode", SYNC_MODES, "sync_mode")
        self.sync_id = QSpinBox()
        self.sync_id.setRange(0, 20)
        self.sync_id.valueChanged.connect(lambda v: self._set("sync_id", v))
        xg.addWidget(QLabel("Sync ID"), 1, 2)
        xg.addWidget(self.sync_id, 1, 3)
        xg.addWidget(QLabel("Tap Tempo CC #"), 2, 0)
        self.tap_tempo_cc = QSpinBox()
        self.tap_tempo_cc.setRange(0, 127)
        self.tap_tempo_cc.setToolTip("Global CC # for all TAP TEMPO commands")
        self.tap_tempo_cc.valueChanged.connect(lambda v: self._set("tap_tempo_cc", v))
        xg.addWidget(self.tap_tempo_cc, 2, 1)
        self.jr_startup = self._combo(xg, 2, 2, "Jr. Startup Mode", JR_STARTUP_MODES, "button_mode")
        holds = ["OFF"] + [f"IA #{n}" for n in range(1, 65)]
        self.menu_hold_1 = self._combo(
            xg, 3, 0, "MENU Hold IA #1", holds, "menu_hold_ia_switch_1",
            "IA Switch whose ON messages are triggered if MENU is held for 2 seconds")
        self.menu_hold_2 = self._combo(
            xg, 3, 2, "MENU Hold IA #2", holds, "menu_hold_ia_switch_2",
            "IA Switch whose ON messages are triggered if MENU is held for 3 seconds")
        self.ia_hold = self._combo(
            xg, 4, 0, "IA Hold Type", IA_HOLD_TYPES, "ia_switch_multi_press",
            "If an IA Switch is held for 1 or 2 seconds, trigger the IA switch on page 1 or 2")
        self.midi_thru = self._check(
            xg, 5, 0, "Allow MIDI Thru", "midi_thru",
            "Jr. can pass all incoming data THRU to its output")
        self.shut_red_leds = self._check(
            xg, 5, 1, "Shut RED LEDS OFF", "shut_red_leds",
            "Shut the LEDs on the IA Switches OFF if in a RED state. Still behaves as a RED state")
        self.global_ia_mode = self._check(
            xg, 5, 2, "Global IA Mode", "global_ia_mode",
            "Stop presets from processing initial states. All IA Switch states are kept between presets")
        self.block_off_ia = self._check(
            xg, 5, 3, 'Block "OFF" IA Switches', "block_off_ia_switches",
            "Block the user from triggering an IA switch if it is OFF (not RED)")
        self.song_mode_arm = self._check(
            xg, 6, 0, "Song Chg: Auto Trigger P1", "song_mode_arm",
            "Default is ARM. Check this box to automatically trigger P1 upon song change")
        self.force_ia_resend = self._check(
            xg, 6, 1, "FORCE IA RESEND (ALL)", "force_ia_resend",
            "ALL presets will re-trigger their IA switches regardless of preset-level settings")
        lay.addWidget(extra)
        lay.addStretch(1)

    def current_frame(self):
        return self._config.frame if self._config is not None else None

    def reload(self) -> None:
        if self._dump is not None:
            self.set_dump(self._dump)

    def set_dump(self, dump) -> None:
        self._dump = dump
        frames = dump.by_type(self.RECORD_TYPE)
        self.missing_note.setVisible(not frames)
        if not frames:
            self._config = None
            self.setEnabled(False)
            return
        self.setEnabled(True)
        self._config = wrap(frames[0])
        self._loading = True
        c = self._config
        self.preset_select.setCurrentIndex(0 if c.preset_select == 6 else 1)
        self.midi_channel.setValue(c.midi_receive_channel + 1)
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
        self.expression.bind(c)
        self.lcd_contrast.setValue(c.lcd_contrast)
        self.tuner_source.setCurrentIndex(c.tuner_data_source if c.tuner_data_source < len(TUNER_SOURCES) else -1)
        for combo, v in (
            (self.sync_mode, c.sync_mode), (self.jr_startup, c.button_mode),
            (self.menu_hold_1, c.menu_hold_ia_switch_1), (self.menu_hold_2, c.menu_hold_ia_switch_2),
            (self.ia_hold, c.ia_switch_multi_press),
        ):
            combo.setCurrentIndex(v if v < combo.count() else -1)
        self.sync_id.setValue(c.sync_id)
        self.tap_tempo_cc.setValue(c.tap_tempo_cc)
        self.midi_thru.setChecked(c.midi_thru)
        self.shut_red_leds.setChecked(c.shut_red_leds)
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

    def set_ia_names(self, names) -> None:
        for box in (self.menu_hold_1, self.menu_hold_2):
            for n in range(64):
                box.setItemText(n + 1, names.label(n))

    def _on_expression(self) -> None:
        if not self._loading:
            self.dirty.emit()

    def _combo(self, grid, row, col, label, items, attr, tip="") -> QComboBox:
        box = QComboBox()
        box.addItems(items)
        box.setToolTip(tip)
        box.currentIndexChanged.connect(lambda i: i >= 0 and self._set(attr, i))
        grid.addWidget(QLabel(label), row, col)
        grid.addWidget(box, row, col + 1)
        return box

    def _check(self, grid, row, col, label, attr, tip) -> QCheckBox:
        box = QCheckBox(label)
        box.setToolTip(tip)
        box.toggled.connect(lambda v: self._set(attr, v))
        grid.addWidget(box, row, col)
        return box

    def preset_offsets(self) -> list[bool]:
        """Per-channel "preset display offset" flags, for MidiGrid.set_device_names()."""
        return [cb.isChecked() for cb in self.offset_boxes]

    def device_names_list(self) -> list[str]:
        """The 16 configured MIDI device names, for MidiGrid.set_device_names()."""
        return [e.text() for e in self.device_names]
