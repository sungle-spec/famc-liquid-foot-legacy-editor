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
        "Presets", "Preset Sorter", "Global", "Songs", "Set Lists", "IA Switches", "Sysex Msgs",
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
    assert tab.midi_on.rowCount() == 20
    assert tab.midi_off.rowCount() == 20


@requires_real_dump
def test_sysexmsg_tab_loads_synthesized_records():
    from lflegacy.codec.frame import Frame
    from lflegacy.ui.tabs import SysexMsgTab

    dump = Dump(frames=[Frame.new(6, i, [0] * 34) for i in range(3)])
    tab = SysexMsgTab()
    tab.set_dump(dump)
    assert len(tab.data_boxes) == 16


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
def test_preset_sorter_move_updates_song_reference(window):
    window.load_dump(Dump.load(REAL_DUMP_PATH))
    from lflegacy.model import wrap

    song = wrap(window._dump.get(2, 0))
    song.set_preset_slot(0, 0)
    window.sorter_tab._on_rows_moved(None, 0, 0, None, 6)
    assert song.preset_slot(0) == 5
    assert window._dirty is True
