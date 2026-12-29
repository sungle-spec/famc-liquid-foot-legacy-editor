# User Guide — Liquid Foot Pro/Junior Legacy Editor

> This editor has **not been tested on real hardware** (see [README.md](README.md)). Treat
> every device-communication feature as best-endeavours until confirmed against a real unit.

## Connecting

The Liquid Foot Pro and Junior only speak **5-pin DIN MIDI** — there is no USB. You'll need:

- A MIDI interface with at least one MIDI **In** and one MIDI **Out** port, connected to the
  device's MIDI IN and MIDI OUT jacks with standard 5-pin DIN cables (In→Out, Out→In).
- On **Pro** units, check the rear-panel **MIDI IN>** switch: it selects whether the unit
  reads MIDI-In from the dedicated MIDI-IN jack (switch left) or from the MIDI-OUT jack in
  single-cable mode (switch right, used with some synced devices). Make sure only **one**
  MIDI-In source is physically connected at a time — the manual warns connecting two can
  damage the unit.
- In the app's **Device** panel, pick your MIDI Out and MIDI In ports and click **Connect**.
  A successful connection reports the model (Pro/Junior) and firmware version.

## Before sending anything to the device

The manual recommends putting the unit into **Advanced MIDI mode** (Utility menu → "MIDI
READY...") before a computer editor sends data, for timing tolerance. The app reminds you of
this once per session before the first send.

**Writes are fire-and-forget** — the legacy protocol has no acknowledgement, so the editor
can never promise a write landed. Reading is safer: damaged or wrong replies are asked for again, and
if the pedal stops answering partway through a full read, your open file is left as it was. After sending, use **From Device** on the same record,
**Configure → Verify Current Record**, or a **Pull Full Dump** to read it back and confirm.

## Partial dumps require firmware ≥ 1.30

Per-record reads/writes (and the "Pull/Push Full Dump" actions, which are built from
per-record transfers) need firmware **1.30 or newer**. Older firmware only supports the
device's own front-panel **Bulk Dump** (Utility menu), which streams everything to a
sequencer/MIDI-OX-style capture — this editor doesn't drive that path; open the resulting
file instead (see below).

## Files

`.syx` files are raw concatenated sysex — the same format the original Java editor and
firmware-level tools produce. **File → Open** loads one; the app tolerates unknown or
truncated records without dropping them, and **Save** never reorders what it doesn't
recognize.

**File → New Blank Rig** starts from empty records. **File → Add Missing Records** fills in whatever
a file lacks, such as IA switches in an older backup. Blank records are real records: sending the
file back as a Full Dump overwrites those slots on the unit. **File → Export Mappings** writes a text
list of preset, song and set list names.

## Editing records

**New**, **Copy** and **Paste** on the toolbar act on the record you're looking at. New clears it and
keeps a copy, so Paste straight afterwards brings it back.

## Using the tabs

The tabs are laid out in the same order, and mostly the same groupings, as the original
PC/MAC editor (matched against recordings of it in use) — if you've used that editor, this
should feel familiar. Every per-record tab (Presets, Songs, Set Lists, IA Switches, Sysex
Msgs) shares the same header: a big record-number spinner, a name field (green "LCD" style),
and **To Device / From Device / All To Device / All From Device** buttons for that record
type.

**Presets** — the 16-row MIDI message table's **Midi Channel** column normally lists the
device names you've set on the **Global** tab (falling back to "Midi N"); pick **SPECIAL** as
the Command and that same column swaps to the 16 special sub-commands (TUNER, STEP, IA Page
Set, Blast chan 1-16, ...). **HELP w/ Data 1 & 2** explains what those special commands, and
the ordinary MIDI commands, expect in the Data 1/Data 2 columns. **PC #** on a channel whose device is
named `AXE-FX` goes up to 383, and `ECLIPSE` up to 999. Below that: **Expression
Pedal Over-Ride** (per-pedal command/channel/CC/min/max) and a 64-button **IA Initial
States** grid (click to cycle Off → Green → Red).

**Songs** — the 12 preset slots (**P1–P12**) are dropdowns showing "N - preset name"; P7–P12
are only used in 12 Button Preset Mode. A slot always points at some preset: unused ones point at
preset 1. P2–P6 each have a **Block** checkbox that stops the button reacting. **Tempo Active** and
**Override Preset Tempos** control whether the song's own tempo is used and whether presets loaded
within the song can override it.

**Set Lists** — 20 song slots (**Song 1–Song 20**) as "N - song name" dropdowns, two columns
of ten.

**IA Switches** — type a name for the switch in the header. The pedal can't store switch names, so
they're kept on this computer and shared by every file you open; **File → Export Mappings** includes
them if you want a copy. Names also appear as tooltips on the Presets tab's IA buttons and in the
MENU Hold lists on Global. One MIDI message table
is shared between the ON and OFF banks — click the banner above it
("MIDI ON MESSAGES (PRESS for MIDI OFF Messages)") to flip which bank you're editing. The
**Switch Group Indicator Dash** at the bottom highlights every switch (S1–S64) sharing the
current switch's group; click one to jump to it.

**Sysex Msgs** — all 140 messages in one table (`# | Name | Link | 01..16`); edit any cell in
place. The **Hex** checkbox toggles how the 16 data-byte columns are displayed (decimal by
default).

**Global** — device-wide settings, grouped as: **Foot Controller Global Parameters** (preset
button mode, MIDI receive channel/sysex number, button scroll speed, firmware version),
**MIDI Device Names** (16 channel names) alongside a **Reserved Personality Names** reference
box (device names like `AXE-FX` or `G-MAJOR` that trigger special handling elsewhere),
**MIDI Channel Preset Displ. Offset** (tick a channel if that device numbers its presets from 1),
**Expression Pedal Setup** (per-pedal command/channel/CC/type), and **Additional Settings** for the
rest. Hover over a setting to see the original editor's explanation. These settings include your
pedals' calibration, so only send Global Settings back to the unit they came from.

**Liquid-Foot Modules** — what the connected unit reports about itself: model, firmware, and which
internal functions it has. Nothing is ticked until you connect. The original never detected the
add-on modules, so those stay empty.

**Preset Sorter** — drag a preset to reorder it, or double-click to rename it. Unlike the original
editor, every Song's preset-slot references are rewritten automatically so each song
still selects the same preset by name.

## What's not supported (or barely)

- **Firmware flashing** (File → Send Firmware...) is implemented but has essentially no
  safety net for this device family — no known-good firmware sample exists anywhere in this
  project's reference material, so there's no hash allowlist and no confirmed header check,
  unlike the companion LF+ tool. It's heavily gated (checklist + typed confirmation) but
  genuinely brick-capable. Read [docs/FIRMWARE_LOADER.md](docs/FIRMWARE_LOADER.md) in full
  before using it — or use the original Java editor or MIDI-OX instead, with **Sysex ID set
  to 127** as the manual requires.
- **IA-Switch, Config, and Sysex-Msg records are unverified against hardware** — see
  [docs/LEGACY_PROTOCOL.md](docs/LEGACY_PROTOCOL.md#contributing-real-world-data). Preset,
  Song, and Setlist are verified byte-exact against a real 2009 backup.

## Reporting issues / contributing data

If you have a real Liquid Foot Pro or Junior, the most valuable thing you can contribute is a
fresh `.syx` backup (Utility → Bulk Dump) or a MIDI capture of a session with the original
editor — either would directly validate or correct the unverified parts of the protocol.
