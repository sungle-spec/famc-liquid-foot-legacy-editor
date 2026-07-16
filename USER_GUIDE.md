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
can never promise a write landed. After sending, use **From Device** on the same record (or
a **Pull Full Dump**) to read it back and confirm.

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
the ordinary MIDI commands, expect in the Data 1/Data 2 columns. Below that: **Expression
Pedal Over-Ride** (per-pedal command/channel/CC/min/max) and a 64-button **IA Initial
States** grid (click to cycle Off → Green → Red).

**Songs** — the 12 preset slots (**P1–P12**) are dropdowns showing "N - preset name"; P2–P6
each have a **Block** checkbox alongside them (Song.pblock). **Tempo Active** and **Tempo
Preset Override** control whether the song's own tempo is used and whether presets loaded
within the song can override it.

**Set Lists** — 20 song slots (**Song 1–Song 20**) as "N - song name" dropdowns, two columns
of ten.

**IA Switches** — IA switches have no name on the wire, so the header shows a computed
**"Switch Not Linked"** / **"Clone of IA Switch N"** status instead. One MIDI message table
is shared between the ON and OFF banks — click the banner above it
("MIDI OFF MESSAGES (PRESS for MIDI ON Messages)") to flip which bank you're editing. The
**Switch Group Indicator Dash** at the bottom highlights every switch (S1–S64) sharing the
current switch's group; click one to jump to it.

**Sysex Msgs** — all 140 messages in one table (`# | Name | Link | 01..16`); edit any cell in
place. The **Hex** checkbox toggles how the 16 data-byte columns are displayed (decimal by
default).

**Global** — device-wide settings, grouped as: **Foot Controller Global Parameters** (preset
button mode, MIDI receive channel/sysex number, button scroll speed, firmware version),
**MIDI Device Names** (16 channel names) alongside a **Reserved Personality Names** reference
box (device names like `AXE-FX` or `G-MAJOR` that trigger special handling elsewhere),
**MIDI Channel Preset Displ. Offset** (16 per-channel checkboxes), **Global Expression Pedal
Config** (per-pedal command/channel/CC/type — the original's per-point SPLIT 25/50/75/100%
calibration isn't exposed here; its wire offsets aren't confirmed), and a trailing
**Additional Settings** section for the rest (LCD contrast, sync/tap-tempo, misc toggles).

**Liquid-Foot Modules** — read-only hardware/firmware detection. Only **Firmware Detected**
is backed by a confirmed field; the individual "Add-on Modules Detected" / "Internal Function
Detection" checkboxes are shown disabled and unchecked because their wire offsets couldn't be
confirmed without a real device — see
[docs/JAR_DIVERGENCES.md](docs/JAR_DIVERGENCES.md#module-detection-bits-liquid-foot-modules-tab-are-not-wired).

**Preset Sorter** — this editor's own addition (not in the original): drag a preset to
reorder it, and every Song's preset-slot references are rewritten automatically so each song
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
