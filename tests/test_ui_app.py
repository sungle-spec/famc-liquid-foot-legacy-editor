"""UI smoke tests: load the real dump into the full app, exercise each tab, edit, save,
and reload byte-exact. Runs headless (QT_QPA_PLATFORM=offscreen, set in conftest.py)."""
from __future__ import annotations

import pytest

from lflegacy.codec.dump import Dump
from lflegacy.ui.app import TAB_ORDER, MainWindow

from .conftest import REAL_DUMP_PATH, requires_real_dump

pytest.importorskip("PySide6")


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    return win


@requires_real_dump
def test_window_loads_real_dump_without_error(window):
    dump = Dump.load(REAL_DUMP_PATH)
    window.load_dump(dump)
    assert window.isEnabled()
    for _title, attr in TAB_ORDER:
        assert getattr(window, attr) is not None


@requires_real_dump
def test_all_seven_tabs_present_in_order(window):
    titles = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    assert titles == [
        "Presets", "Songs", "Set Lists", "IA Switches", "Sysex Msgs", "Global",
        "Liquid-Foot Modules", "Preset Sorter",
    ]


@requires_real_dump
def test_preset_tab_shows_first_preset_name(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    assert window.preset_tab.header.name.text().strip() == "Clean"


@requires_real_dump
def test_editing_preset_name_marks_dirty_and_updates_model(window, qtbot):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    assert window._dirty is False
    window.preset_tab.header.name.setText("Renamed")
    window.preset_tab.header.name.editingFinished.emit()
    assert window._dirty is True
    assert window.preset_tab.current_record().name.strip() == "Renamed"


@requires_real_dump
def test_preset_navigation_updates_header(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    window.preset_tab.goto(1)
    assert window.preset_tab.header.spin.value() == 2


@requires_real_dump
def test_song_tab_shows_preset_slots(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    assert len(window.song_tab.slot_boxes) == 12


@requires_real_dump
def test_setlist_tab_shows_name(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    assert window.setlist_tab.header.name.text().strip() == "Private #001"


@requires_real_dump
def test_iaswitch_tab_loads_synthesized_record():
    from lflegacy.codec.frame import Frame

    dump = Dump(frames=[Frame.new(3, i, [0] * 131) for i in range(4)])
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    from lflegacy.ui.tabs import IASwitchTab

    tab = IASwitchTab()
    tab.set_dump(dump)
    assert tab.midi.rowCount() == 20
    assert tab._bank == 0  # starts on OFF messages, matching the original
    tab._toggle_bank()
    assert tab._bank == 1
    assert tab.midi.rowCount() == 20


@requires_real_dump
def test_sysexmsg_tab_loads_synthesized_records():
    from lflegacy.codec.frame import Frame
    from lflegacy.ui.tabs import SysexMsgTab

    dump = Dump(frames=[Frame.new(6, i, [0] * 34) for i in range(3)])
    tab = SysexMsgTab()
    tab.set_dump(dump)
    assert tab.table.rowCount() == 3
    assert tab.table.columnCount() == 19  # # | Name | Link | 01..16


@requires_real_dump
def test_global_tab_shows_config_fields():
    from lflegacy.codec.frame import Frame
    from lflegacy.ui.tabs import GlobalTab

    values = [0] * 255
    dump = Dump(frames=[Frame.new(4, 0, values)])
    tab = GlobalTab()
    tab.set_dump(dump)
    assert tab.isEnabled()
    assert tab.sysex_id.value() == 0


@requires_real_dump
def test_global_tab_disabled_when_no_config_record():
    from lflegacy.ui.tabs import GlobalTab

    dump = Dump(frames=[])
    tab = GlobalTab()
    tab.set_dump(dump)
    assert not tab.isEnabled()


@requires_real_dump
def test_save_then_reload_round_trips_byte_exact(window, tmp_path):
    original = REAL_DUMP_PATH.read_bytes()
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    out = tmp_path / "out.syx"
    window._path = str(out)
    window.save_file()
    assert out.read_bytes() == original


@requires_real_dump
def test_edit_then_save_reload_preserves_edit(window, tmp_path):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    window.preset_tab.header.name.setText("Edited Name")
    window.preset_tab.header.name.editingFinished.emit()
    out = tmp_path / "edited.syx"
    window._path = str(out)
    window.save_file()

    reloaded = Dump.load(out)
    from lflegacy.model import wrap

    assert wrap(reloaded.get(1, 0)).name.strip() == "Edited Name"


@requires_real_dump
def test_midi_grid_special_command_writes_data1_not_channel(window):
    """The Midi Channel column's SPECIAL sub-command selection is stored in the cell's
    data1 field, not its channel nibble -- see MidiCommandTable.java setMidiChannel(n,
    String) ~L304-312, which special-cases data[n][0]==0 (SPECIAL) to write data[n][2]
    (Data1) instead of data[n][1] (channel)."""
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    grid = window.preset_tab.midi
    cell = grid._cells[0]
    cell.channel = 3
    cell.cmd_index = 0  # SPECIAL
    grid._build_row(0, cell)
    chan_box = grid.cellWidget(0, 2)
    chan_box.setCurrentIndex(5)  # "Blast chan 1-16"
    assert cell.data1 == 5
    assert cell.channel == 3  # untouched


@requires_real_dump
def test_midi_grid_device_names_propagate_from_global_tab(window):
    # The real corpus has no Config record, so GlobalTab.device_names_list() reads straight
    # from the QLineEdit widgets rather than a bound model -- that's exactly what
    # MainWindow._push_device_names() forwards to every MidiGrid.
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    window.global_tab.device_names[0].setText("AXE-FX")
    window._push_device_names()
    grid = window.preset_tab.midi
    assert grid._device_names[0] == "AXE-FX"


@requires_real_dump
def test_song_slot_combo_writes_preset_number(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    window.song_tab.goto(0)
    window.song_tab.slot_boxes[0].setCurrentIndex(5)
    assert window.song_tab.current_record().preset_slot(0) == 5


@requires_real_dump
def test_setlist_slot_combo_writes_song_number(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    window.setlist_tab.goto(0)
    window.setlist_tab.slot_boxes[0].setCurrentIndex(7)
    assert window.setlist_tab.current_record().song_slot(0) == 7


def test_sysexmsg_table_edit_writes_name_and_data():
    from lflegacy.codec.frame import Frame
    from lflegacy.ui.tabs import SysexMsgTab

    dump = Dump(frames=[Frame.new(6, 0, [0] * 34)])
    tab = SysexMsgTab()
    tab.set_dump(dump)
    tab.table.item(0, 1).setText("MyMsg")
    tab.table.item(0, 3).setText("42")
    from lflegacy.model import wrap

    msg = wrap(tab._frames[0])
    assert msg.name.strip() == "MyMsg"
    assert msg.data_byte(0) == 42


@requires_real_dump
def test_preset_sorter_move_updates_song_reference(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    from lflegacy.model import wrap

    song = wrap(window._dump.get(2, 0))
    song.set_preset_slot(0, 0)
    window.sorter_tab._on_rows_moved(None, 0, 0, None, 6)
    assert song.preset_slot(0) == 5
    assert window._dirty is True
