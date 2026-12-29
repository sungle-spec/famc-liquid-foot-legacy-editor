# Changelog

Notable changes to this project, loosely following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
See [GitHub Releases](https://github.com/sungle-spec/famc-liquid-foot-legacy-editor/releases)
for downloadable bundles.

## [Unreleased]

### Fixed

- Song preset slots now reject 252, and Set List song slots now reject 100. Valid stored
  values are 0–251 and 0–99.
- A failed MIDI connect no longer leaves the ports open.
- Save writes through a temporary file, and a failed save now shows an error instead of
  crashing.

### Changed

- Tests run on Ubuntu 24.04 and current GitHub Actions versions. The Linux AppImage is still built on
  Ubuntu 22.04, so it keeps working on Ubuntu 22.04 and Debian 12.
- CI and release builds install the exact package versions in `constraints.txt`.
- The Linux AppImage is built with fixed, checksum-verified versions of `appimagetool` (1.9.1) and the
  AppImage runtime (20251108) instead of whatever was newest that day.
- LICENSE, README, and comments that had been copied from the Liquid Foot+ editor now
  describe this project.

## [0.1.2] — 2026-12-24

The original editor's MIDI code was run against a simulated pedal next to this one
([docs/RE_NOTES.md](docs/RE_NOTES.md)). Every message sent now matches. Still not tested on a real unit.

### Fixed

- If the pedal stopped answering during a full read, the open file was replaced by whatever had
  arrived, with no error. The read now fails and leaves the file alone; if only a few records are
  lost, it names them and asks.
- After a full read, Save no longer overwrites the file that was open before it.
- Damaged replies are read again, and a reply holding the wrong record is refused. Neither was
  checked before.
- Cancel now stops a transfer, and the progress window shows real progress.
- Requests echoed back by MIDI Thru or a looping interface no longer break reading.

### Added

- Names for IA switches, as in the original editor. They're kept on this computer, because the pedal
  can't store them, and shown wherever a switch number appears.

## [0.1.1] — 2026-12-24

The original editor's own code was run side by side with this one to check every field
([docs/RE_NOTES.md](docs/RE_NOTES.md)). That turned up several errors in 0.1.0.

> **If you edited a file with 0.1.0,** check any Song or Set List slot, and the MIDI Thru setting,
> that you changed there. The slot now shows what was really stored: one record later than the name
> you picked. Files you only opened and saved are unaffected.

### Fixed

- Song and Set List slots were off by one, both shown and stored. There is no "(none)" choice: a
  stored 0 is record 1.
- MIDI Thru was inverted.
- "Show OFF as Red" is really "Shut RED LEDS OFF". Many other labels now use the original wording and
  have its tooltips.
- Tuner source names were wrong; pedal types One Shot, Broadcast and IA Trigger could not be chosen;
  IA switch types Quick Tap and Tap Tempo were unnamed.
- PC # values for AXE-FX and ECLIPSE channels are one number instead of two raw bytes, and follow the
  Global display offset. SYSEX BLK message numbers are 1-140.
- MIDI channels are shown as 1-16 everywhere.
- Reading one record from the device no longer jumps back to record 1.

### Added

- New / Copy / Paste for the current record, as on the original toolbar.
- File > New Blank Rig, Add Missing Records, and Export Mappings.
- Global Settings can be read and sent on their own. Jr. startup mode, MENU-hold switches and IA hold
  type are now editable.
- The Modules tab shows what the connected unit reports.
- Rename by double-click in the Preset Sorter.
- A warning before unsaved changes are discarded.

## [0.1.0] — 2026-07-16

First packaged release.

### Added

- **Byte-exact legacy sysex codec** for the Liquid Foot Pro/Junior's MIDI/DIN protocol
  (Preset, Song, IA-Switch, Config, Setlist, SysexMsg), verified against a real 372-record
  device backup — see [docs/LEGACY_PROTOCOL.md](docs/LEGACY_PROTOCOL.md).
- **Full desktop editor** (PySide6): all seven record types across dedicated tabs, plus a
  Preset Sorter that, unlike the original's, keeps Songs pointing at the same presets.
- **Device transfer over MIDI/DIN**: per-record and full-dump pull/push, connection
  detection (Pro vs. Junior, firmware version), and a Read Back & Compare action to work
  around the protocol's fire-and-forget writes.
- **Layout parity with the original PC/MAC editor**: every tab restructured to match the
  original's screens (frame-matched against recordings of it in use), including a
  device-name/SPECIAL-aware MIDI channel column, and a new read-only Liquid-Foot Modules
  diagnostics tab.
- **Integrated firmware loader** (File → Send Firmware...), heavily gated given the total
  absence of known-good firmware samples for this device family — see
  [docs/FIRMWARE_LOADER.md](docs/FIRMWARE_LOADER.md).
- **Standalone packaging**: PyInstaller bundles for macOS (Apple Silicon), Windows (x64),
  and Linux (x86_64 AppImage), built and published via `.github/workflows/build.yml` — see
  [docs/BUILD.md](docs/BUILD.md).

### Known limitations

- Never tested against real hardware (no physical Liquid Foot Pro or Junior was available
  during development) — see the README's status section.
- IA-Switch, Config, and SysexMsg codecs, and the whole device-comms protocol, are
  transcribed from a decompiled Java editor and unverified against a real device.
- Packaged bundles are unsigned (no macOS notarization, no Windows Authenticode); no
  Intel-Mac build.
