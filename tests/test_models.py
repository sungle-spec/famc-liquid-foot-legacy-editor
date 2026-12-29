"""Model-layer tests: typed views over real and synthesized frames."""
from __future__ import annotations

from lflegacy.codec.dump import Dump
from lflegacy.codec.frame import Frame
from lflegacy.model import wrap
from lflegacy.model.config import Config
from lflegacy.model.iaswitch import IASwitch
from lflegacy.model.midi import CMD_CC, CMD_NONE, CMD_PC
from lflegacy.model.preset import BUTTON_GREEN, BUTTON_OFF, Preset
from lflegacy.model.setlist import Setlist
from lflegacy.model.song import Song
from lflegacy.model.sysexmsg import SysexMsg

from .conftest import requires_real_dump


# --- Preset, Song, Setlist against the real corpus ------------------------------------


@requires_real_dump
def test_preset0_name_and_wrap(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    frame = dump.get(1, 0)
    preset = wrap(frame)
    assert isinstance(preset, Preset)
    assert preset.name.strip() == "Clean"


@requires_real_dump
def test_song0_wrap(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    frame = dump.get(2, 0)
    song = wrap(frame)
    assert isinstance(song, Song)
    assert len(song.name) == 16
    assert song.has_extended_fields is True
    assert len(song.midi_messages) == 5


@requires_real_dump
def test_setlist0_wrap(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    frame = dump.get(5, 0)
    setlist = wrap(frame)
    assert isinstance(setlist, Setlist)
    assert setlist.name.strip() == "Private #001"


@requires_real_dump
def test_editing_preset_name_only_changes_that_field(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    frame = dump.get(1, 0)
    original = frame.to_bytes()
    preset = wrap(frame)
    preset.name = "Test Amp"
    edited = frame.to_bytes()
    assert edited != original
    # Only the name region (payload offset 13, 32 nibble bytes) plus the checksum tail changed.
    assert edited[13 + 32:273] == original[13 + 32:273]
    assert edited[:13] == original[:13]
    assert Frame.parse(edited).checksum_ok is True


@requires_real_dump
def test_preset_button_state_round_trip(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    preset = wrap(dump.get(1, 1))
    preset.set_button_state(5, BUTTON_GREEN)
    assert preset.button_state(5) == BUTTON_GREEN
    preset.set_button_state(5, BUTTON_OFF)
    assert preset.button_state(5) == BUTTON_OFF


@requires_real_dump
def test_song_preset_slot_round_trip(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    song = wrap(dump.get(2, 0))
    song.set_preset_slot(0, 42)
    assert song.preset_slot(0) == 42
    raw = song.frame.to_bytes()
    assert Frame.parse(raw).checksum_ok is True


@requires_real_dump
def test_setlist_song_slot_round_trip(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    setlist = wrap(dump.get(5, 0))
    setlist.set_song_slot(3, 7)
    assert setlist.song_slot(3) == 7


# --- MIDI cell semantics -----------------------------------------------------------------


@requires_real_dump
def test_preset_midi_message_cmd_encoding(real_dump_bytes):
    dump = Dump.from_bytes(real_dump_bytes)
    preset = wrap(dump.get(1, 0))
    cells = preset.midi_messages
    assert len(cells) == 16
    cell = cells[0]
    cell.cmd_index = CMD_PC
    cell.channel = 3
    cell.data1 = 5
    assert cell.cmd_name == "PC #"
    assert cell.channel == 3
    assert cell.data1 == 5
    cell.cmd_index = CMD_NONE
    assert cell.is_empty()
    assert cell.data1 == 0 and cell.data2 == 0


def test_midi_cell_cc_round_trip_on_fresh_values():
    from lflegacy.model.midi import MidiCell

    values = [0, 0, 0]
    cell = MidiCell(values, 0)
    cell.cmd_index = CMD_CC
    cell.channel = 10
    cell.data1 = 64
    cell.data2 = 127
    assert cell.cmd_index == CMD_CC
    assert cell.channel == 10
    assert (cell.data1, cell.data2) == (64, 127)


# --- Synthesized types (IASwitch, Config, SysexMsg) --------------------------------------


def _fresh_frame(type_: int, values: list[int], rec_num: int = 0) -> Frame:
    return Frame.new(type_, rec_num=rec_num, values=values)


def test_iaswitch_model_round_trip():
    values = [0] * 131
    f = _fresh_frame(3, values, rec_num=10)
    ia = wrap(f)
    assert isinstance(ia, IASwitch)
    ia.switch_type = 1
    ia.sync_device = 1
    ia.sync_effect_id1 = 5
    ia.group = 3
    ia.is_global = True
    ia.clone_of = 20
    assert ia.switch_type == 1
    assert ia.sync_device == 1
    assert ia.group == 3
    assert ia.is_global is True
    assert ia.clone_of == 20
    on_cells = ia.midi_on_messages
    off_cells = ia.midi_off_messages
    assert len(on_cells) == 20
    assert len(off_cells) == 20
    on_cells[0].cmd_index = CMD_CC
    on_cells[0].data1 = 1
    raw = f.to_bytes()
    reparsed = Frame.parse(raw)
    assert reparsed.checksum_ok is True
    ia2 = wrap(reparsed)
    assert ia2.midi_on_messages[0].cmd_index == CMD_CC


def test_config_model_round_trip():
    values = [0] * 255
    f = _fresh_frame(4, values)
    cfg = wrap(f)
    assert isinstance(cfg, Config)
    cfg.sysex_id = 100
    cfg.midi_receive_channel = 3
    cfg.set_midi_device_name(1, "AXE-FX")
    cfg.preset_select = 12
    assert cfg.sysex_id == 100
    assert cfg.midi_receive_channel == 3
    assert cfg.midi_device_name(1).strip() == "AXE-FX"
    assert cfg.preset_select == 12
    raw = f.to_bytes()
    reparsed = Frame.parse(raw)
    assert reparsed.checksum_ok is True
    assert reparsed.rec_num == 0  # Config has no record number


def test_config_preset_select_rejects_invalid():
    values = [0] * 255
    cfg = wrap(_fresh_frame(4, values))
    cfg.preset_select = 12
    cfg.preset_select = 7  # invalid -- ignored, matching Config.java SetPresetSelect
    assert cfg.preset_select == 12


def test_sysexmsg_model_round_trip():
    values = [0] * 34
    f = _fresh_frame(6, values, rec_num=42)
    msg = wrap(f)
    assert isinstance(msg, SysexMsg)
    msg.data = list(range(16))
    msg.name = "MMC Play"
    msg.link = 5
    assert msg.data == list(range(16))
    assert msg.name.strip() == "MMC Play"
    assert msg.link == 5
    assert msg.datalength == 16
    raw = f.to_bytes()
    reparsed = Frame.parse(raw)
    assert reparsed.checksum_ok is True
    msg2 = wrap(reparsed)
    assert msg2.link == 5
    # The dead "datalength" wire slot mirrors `link` (JAR bug) -- confirm we reproduce it.
    assert reparsed.values[33] == 5


def test_song_preset_slot_rejects_out_of_range():
    song = wrap(_fresh_frame(2, [0] * 76))
    song.set_preset_slot(0, 251)
    assert song.preset_slot(0) == 251
    song.set_preset_slot(0, 252)
    assert song.preset_slot(0) == 251


def test_setlist_song_slot_rejects_out_of_range():
    setlist = wrap(_fresh_frame(5, [0] * 37))
    setlist.set_song_slot(0, 99)
    assert setlist.song_slot(0) == 99
    setlist.set_song_slot(0, 100)
    assert setlist.song_slot(0) == 99


def test_wrap_unknown_type_raises():
    import pytest

    from lflegacy.codec.frame import TYPE_LAYOUT

    f = Frame.new(1, 0, [0] * 130)
    f.type = 99  # simulate an unregistered type without touching TYPE_LAYOUT
    with pytest.raises(ValueError):
        wrap(f)
