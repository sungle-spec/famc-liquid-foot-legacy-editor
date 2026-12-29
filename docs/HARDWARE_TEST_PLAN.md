# Hardware test plan

Nothing in this project has been checked on a real Liquid Foot Pro or Junior. This is the order to do
it in, safest first. Stop at the first step that doesn't match and send the files and notes back; later
steps rely on earlier ones.

| Part | Touches the pedal? | Needs |
|---|---|---|
| [A. Private-dump tests](#a-private-dump-tests) | No pedal needed | A machine holding the 2009 dump |
| [B. Back up and read](#b-back-up-and-read) | Reads only | Pedal, MIDI interface |
| [C. Slot limits](#c-slot-limits) | Reads, then one edit made on the pedal | A spare Song and Set List |
| [D. Editor writes](#d-editor-writes) | Writes to spare records | B and C passed |
| [E. Firmware](#e-firmware) | **Not to be run** | A separate decision |

## A. Private-dump tests

CI can't run 22 tests, because they need a real backup that must stay out of git:

| File | Tests |
|---|---|
| `tests/test_models.py` | 8 |
| `tests/test_roundtrip.py` | 5 |
| `tests/test_ui_app.py` | 5 |
| `tests/test_reorder.py` | 4 |

(CI on Windows and Ubuntu reports two more skips, in `tests/test_simulated_pedal.py`. Those need virtual
MIDI ports, not the dump, and run on the macOS job.)

- [ ] Put the dump at `tests/fixtures/Pro 12-30-2009.syx` (88,536 bytes, 372 records). Another backup
      won't do: the tests check names and values from this one.
- [ ] `git status` must not list it. `.gitignore` covers `tests/fixtures/*.syx`; never use `git add -f`.
- [ ] Quit Logic Pro and any other music software, for the reason given in part B.
- [ ] Run `QT_QPA_PLATFORM=offscreen python -m pytest -q -rs`. Nothing should be skipped for
      "real device dump fixture not present".

## B. Back up and read

**Before connecting**

- [ ] Quit every other MIDI program. Logic Pro, for one, sends control-surface messages
      (`F0 00 00 66 …`) to any MIDI port that appears.
- [ ] Connect only one MIDI-In source. The Pro manual warns that two can damage the unit.
- [ ] Note the model, the firmware version, and the pedal's MIDI Sysex ID. The editor only talks to
      ID 127, the default. If it is something else, write that down before changing it.

> **Take care in the Utility menu.** UP means "yes" on every screen, and ERASE ALL MEMORY is in the same
> cycle as BULK DUMP. Read the display before each press. Don't hold MENU while switching the pedal on:
> that is the erase shortcut.

**The pedal's own backup, made without this editor**

- [ ] Record with a sysex capture program (MIDI-OX on Windows, SysEx Librarian on a Mac), then use
      Utility → BULK DUMP. Save as `bulk-1.syx`.
- [ ] Do it again as `bulk-2.syx`. Compare the two (script below) and note anything that differs.
- [ ] Keep copies somewhere else. Don't go on without this backup.

**Read with the editor.** Reads send only requests.

- [ ] Connect. The model and firmware shown must match the pedal.
- [ ] Firmware 1.30 or newer: **From Liquid-Foot → Full Dump**, then save as `editor-1.syx`. Note the time
      taken and any records reported as not read. Older firmware can't do this; stop here.
- [ ] Compare `bulk-1.syx` with `editor-1.syx`. Every record should match, though Global may differ in the
      preset last used.
- [ ] Compare these with the pedal's own menus, for the three record types no real dump has covered:
  - **IA switches:** type, group, and the ON and OFF messages, for three switches you know well.
  - **Global (Config):** Sysex ID, receive channel, MIDI Thru (stored inverted), button mode, and each
    expression pedal's type.
  - **Sysex messages:** one that is in use. The script prints its two link bytes; the original
    editor always writes them the same, and we don't know whether the pedal does.
- [ ] Unplug the MIDI cable partway through another full read. The editor must report it and leave the
      open file unchanged.

Save this as `check.py` outside the repo and run it from the repo folder, with one or two files:
`PYTHONPATH=. python /path/to/check.py bulk-1.syx editor-1.syx`. It never writes anything.

```python
import sys
from lflegacy.codec.dump import Dump
from lflegacy.codec.frame import TYPE_NAMES, Frame
from lflegacy.model import wrap

dumps = [Dump.load(p) for p in sys.argv[1:]]
for path, d in zip(sys.argv[1:], dumps):
    frames = [f for f in d.frames if isinstance(f, Frame)]
    presets = [wrap(f).preset_slot(i) for f in d.by_type(2) for i in range(12)]
    songs = [wrap(f).song_slot(i) for f in d.by_type(5) for i in range(20)]
    print(path, d.counts(), "unrecognised:", len(d.frames) - len(frames))
    print("  bad checksums:", [(TYPE_NAMES[f.type], f.rec_num + 1) for f in frames if not f.checksum_ok])
    print("  highest preset slot (limit 251):", max(presets, default=None))
    print("  highest set list slot (limit 99):", max(songs, default=None))
    print("  sysex links that differ:", [f.rec_num + 1 for f in d.by_type(6) if f.values[32] != f.values[33]])
if len(dumps) == 2:
    a, b = ({(f.type, f.rec_num): f.values for f in d.frames if isinstance(f, Frame)} for d in dumps)
    for key in sorted(a.keys() | b.keys()):
        if a.get(key) != b.get(key):
            print("differs:", TYPE_NAMES[key[0]], key[1] + 1)
```

## C. Slot limits

The editor now refuses Song preset slots above 251 and Set List song slots above 99 (stored values,
counting from 0). The evidence isn't unanimous:

| Source | Presets | Songs |
|---|---|---|
| 2009 dump | 252 records, none pointing past the end | 100 records, none pointing past the end |
| Manuals, feature list | 252 | 100 |
| Manuals, memory layout and Auto Load | **253** ("in version 1.04 of firmware") | 100, numbered 000–099 |
| Original editor | 252 records, but a slot setter that accepts a stored 252 | 100 records, but a slot setter that accepts a stored 100 |

The pedal numbers from 000 and the editor from 1, so **the editor's preset 252 is the pedal's 251**. If a
unit does hold a stored 252 or 100, the editor keeps it when loading and saving, and shows it as
`(invalid: 253)` or `(invalid: 101)`.

**1. Look only**

- [ ] Run `check.py` on `bulk-1.syx` and note both highest slots.
- [ ] In Preset mode, scroll to the last preset. Is it 251 or 252?
- [ ] In a Song's preset screen (MENU + P2 in Preset or Song mode), scroll `PS:` to its highest number and
      write it down. Leave with MENU. **Don't press SELECT (S16 on a Pro): it saves.**
- [ ] Do the same for a Set List's song number (MENU + P2 in Set List mode).

**2. One edit, made on the pedal.** This shows what is really stored, without the editor writing anything.

- [ ] Pick a Song and a Set List you don't use. Write down the current value of the first slot in each.
- [ ] On the pedal, set the Song's first slot to the highest preset it offers and save with SELECT.
- [ ] In the editor, open `editor-1.syx`, go to that Song and press **From Device**. Save as
      `slots.syx`, not over `editor-1.syx`, and run `check.py` on it.
- [ ] Do the same with the Set List's first slot and the highest song.
- [ ] Put both slots back on the pedal, read them again, and check they match `bulk-1.syx`.

| Highest stored value | Meaning |
|---|---|
| 251 and 99 | The limits are right |
| 252 or 100 | A limit is one too low. Report it with the firmware version; don't edit Songs or Set Lists with the editor on that unit |
| Anything else | The slot format is misunderstood. Stop |

## D. Editor writes

Only once B and C pass, and only to the spare Song and Set List. Put the pedal in Advanced MIDI mode
first (Utility menu). Don't use **All To Device** or **To Liquid-Foot → Full Dump** anywhere in this part.

- [ ] Send the spare Song back unchanged (**To Device**), then **Configure → Verify Current Record**.
- [ ] Set its first slot to preset 252, send, verify, and check that the pedal selects its preset 251.
- [ ] Same for the spare Set List: send unchanged, then with song 100 (the pedal's 099).
- [ ] Send one spare IA switch, then one spare Sysex message: unchanged first, then with one edit.
- [ ] Send `bulk-1.syx`'s versions of all four back and verify each.
- [ ] Switch the pedal off and on, read everything again as `editor-2.syx`, and compare it with
      `editor-1.syx`. Only Global's last-used values should differ.

Global settings come last and are optional, because that record holds the expression-pedal calibration.
Be ready to recalibrate. Read it, send it back unchanged straight away to the same unit, verify it, and
check that every expression pedal still covers its full range.

## E. Firmware

**Don't flash anything as part of this plan.** There is no known-good firmware file for these models,
so a bad result couldn't be told apart from a bad file. See [FIRMWARE_LOADER.md](FIRMWARE_LOADER.md).

What can be done without a pedal:

- [ ] Find a genuine firmware `.syx` for each model, and note its source, version and SHA-256.
- [ ] Load it in **File → Send Firmware...** with no pedal connected, and check what the loader reports.
      Don't arm it.
- [ ] Compare its header with [FIRMWARE_LOADER.md](FIRMWARE_LOADER.md) and add the hash to the loader.

A first real flash needs the owner's separate agreement, that genuine file, a unit they can afford to
lose, and a rehearsed rescue start-up (S16 + power on a Pro, S4 + power on a Junior).

## What to send back

`bulk-1.syx`, `bulk-2.syx`, `editor-1.syx`, `slots.syx` and `editor-2.syx`; the output of `check.py`; the
model, firmware version, MIDI interface and operating system; and any error messages word for word.
Backups are private: don't attach them to a public issue or commit them.
