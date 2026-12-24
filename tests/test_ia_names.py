import json

import pytest

from lflegacy.model import wrap
from lflegacy.ui.app import MainWindow
from lflegacy.ui.ia_names import IANames


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    win.new_file()
    return win


def _type_name(window, idx, text):
    window.iaswitch_tab.goto(idx)
    field = window.iaswitch_tab.header.name
    field.setText(text)
    field.editingFinished.emit()


def test_name_is_remembered_next_time(window, qtbot):
    _type_name(window, 4, "Drive")
    again = MainWindow()
    qtbot.addWidget(again)
    again.new_file()
    again.iaswitch_tab.goto(4)
    assert again.iaswitch_tab.header.name.text() == "Drive"
    again.iaswitch_tab.goto(5)
    assert again.iaswitch_tab.header.name.text() == ""


def test_name_never_touches_the_rig_file(window):
    before = window._dump.to_bytes()
    _type_name(window, 4, "Drive")
    assert window._dump.to_bytes() == before
    assert not window._dirty


def test_name_appears_wherever_the_switch_is_referred_to(window):
    wrap(window._dump.get(3, 0)).clone_of = 5
    _type_name(window, 4, "Drive")
    window.iaswitch_tab.goto(0)
    assert window.iaswitch_tab.status_label.text() == "Clone of IA #5 - Drive"
    assert window.preset_tab.ia_states._buttons[4].toolTip() == "Drive"
    assert window.iaswitch_tab.dash._buttons[4].toolTip() == "Drive"
    assert window.global_tab.menu_hold_1.itemText(5) == "IA #5 - Drive"
    assert window.mappings_text().endswith("IA SWITCHES\n-----------\n5   Drive\n")


def test_unreadable_names_file_is_kept(tmp_path):
    path = tmp_path / "names.json"
    path.write_text("{not json")
    names = IANames(path)
    assert names.get(0) == ""
    names.set(0, "Tuner")
    assert json.loads(path.read_text())[0] == "Tuner"
    assert (tmp_path / "names.unreadable").read_text() == "{not json"
