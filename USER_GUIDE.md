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

## What's not supported (or barely)

- **Firmware flashing** (Tools → Firmware Loader...) is implemented but has essentially no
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
