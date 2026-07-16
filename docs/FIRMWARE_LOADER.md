# Firmware Loader (integrated, use at your own risk)

> **This has meaningfully weaker safety guarantees than the sibling
> [famc-liquid-foot-usb-editor](https://github.com/sungle-spec/famc-liquid-foot-usb-editor)
> project's standalone `lffirmware` tool for the Liquid Foot+.** That tool validates every
> image against a SHA-256 allowlist of 241 known-genuine FAMC firmware releases, and knows
> the LF+ firmware header byte-for-byte. Neither exists here. Read this whole document before
> using **Tools → Firmware Loader...**.

## Why the safety net is thinner here

This project was built from two manuals, a decompiled copy of the original Java editor, and
one real device backup (`.syx`) — see [LEGACY_PROTOCOL.md](LEGACY_PROTOCOL.md). **No firmware
file for the legacy Liquid Foot Pro or Junior turned up anywhere in that material.** The
donor project's reference archive (which is comprehensive for the *Liquid Foot+* line — 241
firmware releases spanning v3.34 to v6.32) was searched specifically for anything matching
this device's older versioning (the manuals cite Pro firmware 1.90 and Junior firmware
1.58b) and came up empty. Concretely, this loader does **not** have:

- A SHA-256 allowlist to confirm a file is a real FAMC release.
- A confirmed firmware header signature (LF+'s is known to be `F0 00 00 7C 08 06`; this
  device's is not).
- Any way to distinguish Pro firmware from Junior firmware, or catch a wrong-model file.

What it *can* check is generic MIDI sysex framing: the file is exactly one `F0...F7` message,
every payload byte is a valid MIDI data byte (`<= 0x7F`), and it's not absurdly small. That is
a sanity check on the file's *shape*, not a claim about its *contents*. See
`lflegacy/firmware.py` for the exact checks (`validate_image()`).

## What it does

Reproduces exactly what the decompiled Java editor did on the wire
(`MidiFootController.SendFirmwareSysexFile`, ~L959): reads the file and sends it as **one
raw MIDI sysex message**, no app-level chunking, no acknowledgement. On top of that:

- The structural checks above, shown before you can proceed.
- Keeps your computer awake for the duration of the send (a sleeping laptop mid-flash is a
  guaranteed brick).
- A full session log (`~/LFLegacyFirmware-logs/`), timestamped, kept regardless of outcome.
- A gate that requires: a plausible file, an explicit "I have verified this myself" checkbox,
  every item in an 8-point checklist ticked, and typing `FLASH` to arm the button — all in one
  screen, all re-checked live as you interact with it (`lflegacy/ui/firmware_dialog.py`).

## Before you use this

1. **Back up your rig first** (File → Save in the main editor) and confirm you can reopen it.
2. Per the manual, **set the device's Sysex ID to 127** before attempting a firmware load —
   stated as a hard requirement for firmware transfer. In normal operation the device must
   also be in **Preset mode**, not the menu system.
3. Put the device into its firmware-wait state — either the normal path (Utility menu →
   Advanced MIDI, recommended by the manual for "SYSEX dumps, FIRMWARE, or working with the
   PC Editor") or the **power-up rescue override** below, which is the one to use if the unit
   is too damaged to navigate its menu.
4. Only have **one** MIDI-In source physically connected — the Pro manual specifically warns
   that connecting two can damage the unit (see the rear-panel MIDI IN> switch note in
   [USER_GUIDE.md](../USER_GUIDE.md)).
5. Have the firmware file **from a source you trust**, matching your exact model. This tool
   cannot confirm either of those things for you.

## Power-up rescue override — a documented firmware-wait entry point

Both manuals list power-up button overrides: hold the button, then power the unit on, and
keep holding until it passes its startup tests. One combo exists specifically to force
firmware-load mode — the closest thing this device family has to the LF+'s "hold B7 while
powering on" bricked-unit recovery path:

| Model | Combo | Effect |
|---|---|---|
| Pro | **S16 + Power On** | MIDI/Firmware Load (troubleshoot mode) |
| Junior | **S4 + Power On** | MIDI/Firmware Load (troubleshoot mode) |

Two adjacent overrides exist on the same table and may be worth knowing about even though
they aren't firmware-specific: **S13 + Power On** ("Special Utility Processing — will detect
what needs processing") and **S15 + Power On** ("Normal power-on w/override, troubleshoot
mode"). `MENU + Power On` is the full memory-erase override — unrelated to firmware, but
listed right next to these, so don't reach for it by mistake.

The device also has its own safety net: if a firmware update is interrupted by power loss
mid-flash, **the unit automatically resumes loading firmware on the next power-on** rather
than staying bricked — per both manuals' "Turning the Power On" notes.

## If you get `FL-100-xxx-xxx-xxx`

Per the manual, this means the device considers incoming data corrupt or too fast to trust,
and it's the one documented firmware-specific error code. Its fix, per the manual, is to
**shorten the delay between buffers or increase the transmit speed** of whatever's sending —
worded for tools (MIDI-OX and, per the manual, the original PC/MAC editor) that chunk the
send into buffers with an inter-buffer delay (256 buffers/256 bytes/40ms, or 1024
buffers/1024 bytes/70ms, are the manual's suggested settings). **This loader does not chunk
at all** — it sends the whole file as one MIDI message, matching what the decompiled JAR
itself does, and lets the MIDI interface/OS driver pace it over the physical 31.25 kbaud DIN
link. If you hit this error with this loader, there's currently no in-app way to slow it down;
MIDI-OX with the manual's suggested buffer settings is the documented fallback.

## What you need

- A MIDI interface with an output cabled to the device's MIDI IN.
- The firmware `.syx` file for your model.
- **Tools → Firmware Loader...** in the main editor (confirms a warning dialog, then opens
  the loader).

## Where the wire-format details come from

- Single-sysex-blob transmission: `MidiFootController.SendFirmwareSysexFile` in the
  decompiled JAR (`reference/jar_decompiled/liquidfoot/`, not committed — gitignored
  reference material).
- Sysex ID = 127 requirement, and the general firmware-load procedure: both manuals
  (`LiquidFoot_PRO_v190.pdf`, `LiquidFoot_JR_v158b.pdf`), which state it explicitly but
  (like the rest of the sysex protocol) never give a byte-level spec — see
  [LEGACY_PROTOCOL.md](LEGACY_PROTOCOL.md).
- The 31.25 kbaud DIN-transfer time estimate and the "send as one blob, let the driver pace
  it" approach are ported from the sibling project's `lffirmware/send.py`, which validated
  the same mechanism against the LF+ line.

## Contributing a real firmware sample

If you have a genuine Liquid Foot Pro or Junior firmware `.syx` file (from your original
editor install, a FAMC download you kept, or anywhere else you trust), it would let this
loader gain the same hash-allowlist and header-signature protection the LF+ tool has. Until
then, treat every use of this feature as flying without a net.

## Risk statement

This tool can permanently damage your device, and — unlike the LF+ loader, which has been
run against real hardware by testers — it has **never been run against a real Liquid Foot
Pro or Junior at all**. It is independent, unofficial, unsupported, and provided as-is. Never
use it without a backup, and never on a device you can't afford to lose.
