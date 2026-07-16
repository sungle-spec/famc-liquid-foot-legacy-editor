# Changelog

Notable changes to this project, loosely following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
See [GitHub Releases](https://github.com/sungle-spec/famc-liquid-foot-legacy-editor/releases)
for downloadable bundles.

## [0.1.0] — 2026-07-16

First packaged release.

### Added

- **Byte-exact legacy sysex codec** for the Liquid Foot Pro/Junior's MIDI/DIN protocol
  (Preset, Song, IA-Switch, Config, Setlist, SysexMsg), verified against a real 372-record
  device backup — see [docs/LEGACY_PROTOCOL.md](docs/LEGACY_PROTOCOL.md).
- **Full desktop editor** (PySide6): all seven record types across dedicated tabs, plus a
  Preset Sorter (drag-and-drop reordering with automatic Song-reference rewriting) not
  present in the original Java editor.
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
