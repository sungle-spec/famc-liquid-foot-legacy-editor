# FAMC Liquid Foot (Pro / Junior) — Legacy Editor

A native, cross-platform editor for FAMC's **legacy Liquid Foot Pro and Junior** MIDI foot
controllers (2009–2013 era firmware). These are the predecessors of the **Liquid Foot+**
family and communicate **only over 5-pin MIDI/DIN sysex — there is no USB**. FAMC, LLC went
out of business; the original editor was a Java (Xojo-less, plain Swing) desktop app that is
increasingly hard to run on modern systems. This project rebuilds it in **Python + PySide6**.

> **Companion project:** [famc-liquid-foot-usb-editor](https://github.com/sungle-spec/famc-liquid-foot-usb-editor)
> is the sibling editor for the newer **Liquid Foot+** family (USB-serial + MIDI). Its wire
> format is the direct descendant of this device's protocol, and this project reuses its
> codec architecture, MIDI transport, and UI widget library.

**Connecting:** the pedal needs a MIDI interface with standard 5-pin cables. The interface itself can
plug into your computer by USB. For pedals with their own USB port, use the companion project above.

## ⚠️ Status: no physical hardware available

**Latest release: [v0.1.2](https://github.com/sungle-spec/famc-liquid-foot-legacy-editor/releases/tag/v0.1.2)**
— packaged bundles for macOS, Windows, and Linux; see [Download](#download) and
[CHANGELOG.md](CHANGELOG.md).

This editor was built entirely from the manufacturer's manuals, a decompiled copy of the
original Java editor, and one real-world device backup (`.syx`). It has **not been tested
against a physical Liquid Foot Pro or Junior**. Best-endeavours only:

- The **Preset, Song, and Setlist** codecs are verified **byte-exact** against a real 2009
  device backup (372 records) — high confidence.
- The **IA-Switch, Config, and SysexMsg** codecs match the original editor field for field, checked
  by running its own code ([docs/RE_NOTES.md](docs/RE_NOTES.md)), but are **not yet verified against
  real hardware**.
- The **device-comms protocol** sends exactly the messages the original editor sends, checked by running
  both against a simulated pedal, but is also **not yet verified against real hardware**. See
  [docs/LEGACY_PROTOCOL.md](docs/LEGACY_PROTOCOL.md).
- Device writes are **fire-and-forget** (the original protocol has no acknowledgement). The
  editor never claims a write succeeded — use the **Read Back & Compare** action to confirm.
- **Firmware flashing** (File → Send Firmware...) is implemented but has a meaningfully
  thinner safety net than it sounds: no known-good firmware sample for this device family
  exists anywhere in the material this project was built from, so unlike the companion LF+
  firmware loader, there is no hash allowlist and no confirmed firmware header to check a
  file against. Heavily gated (checklist + typed confirmation) but genuinely brick-capable —
  read [docs/FIRMWARE_LOADER.md](docs/FIRMWARE_LOADER.md) before using it.

If you own a Liquid Foot Pro or Junior, a real device backup or a capture of a MIDI
conversation with the original editor would let the unverified parts be confirmed — see
[CONTRIBUTING dumps](docs/LEGACY_PROTOCOL.md#contributing-real-world-data).

## What it does

Open, edit, and save `.syx` backups losslessly (unmapped bytes are preserved byte-for-byte),
and — best-endeavours — read from and write to a real device over MIDI/DIN. The tabs mirror
the original PC/MAC editor's screens (matched against recordings of it in use), in its order:

- **Presets** (252): name, 16 MIDI messages (with a device-name/SPECIAL-command aware
  channel column), IA-switch initial states (64), IA overrides, expression-pedal overrides,
  tempo/tuning flags.
- **Songs** (100): name, 12 preset slots as name dropdowns (P1–P12), per-slot block
  flags, MIDI trigger messages.
- **Set Lists** (20): name, 20 song slots as name dropdowns.
- **IA Switches** (64): a shared ON/OFF MIDI message table (toggle banner), switch type, sync
  device/effect, group, and a Switch Group Indicator Dash.
- **Sysex Msgs** (140): a single-table user-programmable sysex message library.
- **Global**: MIDI channel/device names, sysex ID, tuner/tap-tempo, expression-pedal config,
  display, and more.
- **Liquid-Foot Modules**: read-only, showing what the connected unit reports about itself.
- **Preset Sorter**: drag-and-drop preset reordering that, unlike the original's, also updates the
  Songs that use those presets.

## Download

Prebuilt bundles for macOS (Apple Silicon), Windows (x64), and Linux (x86_64 AppImage) are
attached to each [GitHub Release](https://github.com/sungle-spec/famc-liquid-foot-legacy-editor/releases).
They're **unsigned** — macOS Gatekeeper and Windows SmartScreen will both warn on first
launch; see [docs/BUILD.md](docs/BUILD.md) for the one-time steps to get past that. No
Intel-Mac build is offered (no free Intel CI runners); Intel Mac users should run from
source below.

## Getting started

```
python -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows
pip install -r requirements-dev.txt
python -m lflegacy
```

See [docs/BUILD.md](docs/BUILD.md) to build a standalone bundle yourself.

## Documentation

- [docs/LEGACY_PROTOCOL.md](docs/LEGACY_PROTOCOL.md) — the sysex wire format (reverse-engineered
  from the decompiled Java editor, verified against a real dump where possible).
- [docs/JAR_DIVERGENCES.md](docs/JAR_DIVERGENCES.md) — every place this editor deliberately
  differs from the original Java editor's (buggy) behaviour, and why.
- [docs/RE_NOTES.md](docs/RE_NOTES.md) — how the original editor was analysed, and what that found.
- [docs/BUILD.md](docs/BUILD.md) — building standalone packages.
- [docs/HARDWARE_TEST_PLAN.md](docs/HARDWARE_TEST_PLAN.md) — how to check the editor on a real pedal safely.
- [docs/FIRMWARE_LOADER.md](docs/FIRMWARE_LOADER.md) — the integrated firmware loader and why
  its safety guarantees are weaker than the companion LF+ tool's. Read before use.
- [CHANGELOG.md](CHANGELOG.md) — notable changes per release.

## License

MIT — see [LICENSE](LICENSE).
