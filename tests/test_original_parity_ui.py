"""UI behaviour recovered from the original editor (see docs/RE_NOTES.md)."""
import pytest
from PySide6.QtWidgets import QMessageBox

from lflegacy.codec.dump import Dump
from lflegacy.codec.frame import Frame
from lflegacy.comms.protocol import parse_connection_reply
from lflegacy.model import midi as M
from lflegacy.model import wrap
from lflegacy.model.blank import BLANKABLE_TYPES, add_missing, blank_values
from lflegacy.ui.app import MainWindow


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.new_file()
    return win


def _with_config(window, **attrs):
    cfg = wrap(Frame.new(4, 0, [0] * 255))
    for k, v in attrs.items():
        setattr(cfg, k, v)
    window._dump.frames.append(cfg.frame)
    window.load_dump(window._dump)
    return wrap(window._dump.get(4, 0))


# --- slots are 0-based: stored 0 is record 1, and there is no "none" --------------------------


def test_song_slot_zero_is_preset_one(window):
    wrap(window._dump.get(1, 0)).name = "First"
    wrap(window._dump.get(1, 5)).name = "Sixth"
    song = wrap(window._dump.get(2, 0))
    song.set_preset_slot(1, 5)
    window.song_tab.reload()
    box = window.song_tab.slot_boxes
    assert box[0].currentText() == "1 - First"
    assert box[1].currentText() == "6 - Sixth"
    assert box[0].count() == 252
    box[0].setCurrentIndex(box[0].findText("6 - Sixth"))
    assert song.preset_slot(0) == 5


def test_setlist_slot_zero_is_song_one(window):
    wrap(window._dump.get(2, 0)).name = "Opener"
    window.setlist_tab.reload()
    assert window.setlist_tab.slot_boxes[0].currentText() == "1 - Opener"
    assert window.setlist_tab.slot_boxes[0].count() == 100


def test_out_of_range_slot_is_shown_but_not_rewritten(window):
    setlist = wrap(window._dump.get(5, 0))
    setlist.values[17] = 200
    window.setlist_tab.reload()
    assert window.setlist_tab.slot_boxes[0].currentIndex() == -1
    assert setlist.song_slot(0) == 200


def test_p7_to_p12_only_editable_in_12_button_mode(window):
    boxes = window.song_tab.slot_boxes
    assert boxes[5].isEnabled() and not boxes[6].isEnabled()
    window.song_tab.preset_mode.setCurrentIndex(1)
    assert boxes[6].isEnabled() and boxes[11].isEnabled()


# --- Global: polarity and ranges -------------------------------------------------------------


def test_midi_thru_is_stored_inverted(window):
    cfg = _with_config(window, midi_thru=False)
    assert cfg.values[217] == 1
    window.global_tab.midi_thru.setChecked(True)
    assert cfg.values[217] == 0


def test_pedal_type_reaches_all_six_modes_on_every_pedal(window):
    cfg = _with_config(window)
    for p, row in enumerate(window.global_tab.expression.rows):
        assert row["type"].count() == 6
        row["type"].setCurrentIndex(5)
        assert cfg.exp_type(p) == 5


def test_loading_global_does_not_alter_it(window):
    values = [(i * 37) % 256 for i in range(255)]
    window._dump.frames.append(Frame.new(4, 0, list(values)))
    window.load_dump(window._dump)
    assert window._dump.get(4, 0).values == values


# --- MIDI grid -------------------------------------------------------------------------------


def _pc_cell(chan=0, d1=0, d2=0):
    cell = M.MidiCell([0x70, 0, 0], 0)
    cell.cmd_index = M.CMD_PC
    cell.channel, cell.data1, cell.data2 = chan, d1, d2
    return cell


@pytest.mark.parametrize("name,offset,shown,stored", [
    ("MIDI 1", False, 5, (5, 0)),
    ("MIDI 1", True, 5, (4, 0)),
    ("AXE-FX", False, 300, (1, 44)),
    ("AXE-FX", True, 384, (1, 127)),
    ("ECLIPSE", False, 999, (3, 231)),
])
def test_program_change_numbering(name, offset, shown, stored):
    cell = _pc_cell()
    M.store_data1(cell, shown, name, offset)
    assert (cell.data1, cell.data2) == stored
    assert M.shown_data1(cell, name, offset) == shown
    assert M.data1_spec(cell, name, offset).hi >= shown


def test_grid_follows_global_device_name_and_offset(window):
    cfg = _with_config(window)
    cell = wrap(window._dump.get(1, 0)).midi_messages[0]
    cell.cmd_index = M.CMD_PC
    M.store_data1(cell, 300, "AXE-FX")
    window.preset_tab.reload()
    window.global_tab.device_names[0].setText("AXE-FX")
    window.global_tab._set_device_name(1)
    assert window.preset_tab.midi.cellWidget(0, 3).value() == 300
    window.global_tab.offset_boxes[0].setChecked(True)
    assert cfg.midi_chan_pc_offset(1)
    assert window.preset_tab.midi.cellWidget(0, 3).value() == 301


def test_sysex_block_shown_one_based(window):
    grid = window.preset_tab.midi
    cell = grid._cells[0]
    grid._set_cmd(0, M.CMD_SPECIAL)
    grid._set_channel(0, M.SPECIAL_SYSEX_BLK)
    grid.cellWidget(0, 4).setValue(140)
    assert cell.data2 == 139


# --- records ---------------------------------------------------------------------------------


def test_clear_then_paste_restores_the_record(window):
    window.preset_tab.goto(3)
    preset = window.preset_tab.current_record()
    preset.name = "Keeper"
    before = list(preset.values)
    window.clear_record()
    assert window.preset_tab.current_record().name.strip() == "NO PRESET"
    assert window.preset_tab._index == 3  # stays on the same record
    window.paste_record()
    assert window._dump.get(1, 3).values == before


def test_global_cannot_be_cleared_or_invented(window):
    assert 4 not in BLANKABLE_TYPES
    assert window._dump.by_type(4) == []
    _with_config(window)
    window.tabs.setCurrentIndex(5)
    assert window._current_tab() is window.global_tab
    before = list(window._dump.get(4, 0).values)
    window.clear_record()
    assert window._dump.get(4, 0).values == before


def test_add_missing_only_fills_gaps():
    dump = Dump(frames=[Frame.new(3, 7, [9] * 131)])
    assert add_missing(dump, (3,)) == 63
    assert dump.get(3, 7).values == [9] * 131
    assert dump.get(3, 8).values == blank_values(3)
    assert add_missing(dump, (3,)) == 0


def test_new_blank_rig_survives_save_and_load(window):
    again = Dump.from_bytes(window._dump.to_bytes())
    assert again.counts() == {1: 252, 2: 100, 3: 64, 5: 20, 6: 140}


def test_mappings_export_lists_names(window):
    wrap(window._dump.get(1, 1)).name = "Crunch"
    text = window.mappings_text()
    assert text.startswith("PRESETS\n-------\n1   NO PRESET")
    assert "\n2   Crunch" in text and "SETLISTS\n--------\n" in text


def test_unsaved_changes_need_confirmation(window, monkeypatch):
    window._mark_dirty()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Cancel)
    dump = window._dump
    window.new_file()
    assert window._dump is dump


# --- module detection comes from the connection reply ----------------------------------------


def test_modules_shown_from_connection_reply(window):
    raw = bytes([0xF0, 0, 0, 0x7F, 1, 90, 1, 0, 1, 5, 0, 0, 0, 0, 0, 0, 0xF7])
    window.modules_tab.set_device_info(parse_connection_reply(raw))
    assert [b.isChecked() for b in window.modules_tab.internal_boxes] == [True, False, True, False, False]
    assert "1.90 (Liquid-Foot Jr.)" in window.modules_tab.firmware_label.text()
    window.modules_tab.set_device_info(None)
    assert "NONE DETECTED" in window.modules_tab.firmware_label.text()


# --- files saved by the original -------------------------------------------------------------


def test_original_config_padding_is_accepted():
    """The original's Config buffer is two bytes too long, leaving 00 00 after its F7."""
    config = Frame.new(4, 0, [1] * 255).to_bytes()
    setlist = Frame.new(5, 2, [33] * 37).to_bytes()
    dump = Dump.from_bytes(config + b"\x00\x00" + setlist)
    assert dump.counts() == {4: 1, 5: 1}
