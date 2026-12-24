# Divergences from the original Java editor

The original 2013 `Liquid-Foot.jar` editor has a few bugs in its decompiled source. Policy:
**parse correctly, emit device-compatible bytes, document every divergence here.** A device
that has been receiving the JAR's (buggy) output for a decade should keep receiving
bit-identical output from this editor by default; the corrected behaviour is available but
never silently on by default where it would change wire bytes.

## IA-Switch has no name field on the wire

`IASwitch.java` has an in-memory `name` field with `GetName()`/`SetName()`, but neither
`SetFromSysex()` (~L334–376) nor `SetToSysex()` (~L380–465) ever reads or writes it — the
131-value payload (`midiOn` 60 + `midiOff` 60 + `iaType` 1 + `SyncDevice` 1 +
`SyncDeviceEffectID1` 1 + `SyncDeviceEffectID2` 1 + `config` 7 = 131, matching
`IAS_LENGTH`) has no room for it, and the byte-count confirms there is no hidden slot. IA
switches are identified by number only (1–64), as the manuals' front-panel UI implies. The original
keeps names in its own preferences file (`LiquidConfig.dat`), one list per computer.

**This editor:** does the same, in `ui/ia_names.py`. `model/iaswitch.py` has no `name` property, and
names are never sent to the device or saved in a `.syx`.

## SysexMSG `sysexdatalength` slot is dead — always mirrors `sysexlink`

`SysexMSG.java` has a copy-paste bug that hits **both** directions: `SetFromSysex()` (L173)
writes the decoded `sysexdatalength` nibbles into `this.sysexlink[n]` instead of
`this.sysexdatalength[n]`, and `SetToSysex()` (L218–219) does the same on encode — it reads
`this.sysexlink[n]` to emit the second slot instead of `this.sysexdatalength[n]`. The intended
`sysexdatalength` field (always `16`, set once in `ClearSysexMSG()`) is therefore **never
transmitted**; the wire always carries the `sysexlink` value twice, once in its own slot and
once in what was meant to be the datalength slot.

**This editor:** decodes the record as `data(16) + name(16) + link(1) + link_dup(1)`,
exposing `link_dup` as a raw preserved field (not a semantic `datalength`) so unedited
records still round-trip byte-exact; a separate `datalength` model property is
editor-local only (defaults to 16, per `ClearSysexMSG()`) and is **not written to the wire**,
since we don't know whether real firmware expects the second slot to hold something
meaningful that the JAR simply never sends. Treat this as **unverified** — see
[LEGACY_PROTOCOL.md](LEGACY_PROTOCOL.md#contributing-real-world-data).

## `SetToSysex` field-emit order preserved everywhere

Several JAR encoders reuse scratch fields (e.g. `config[1]`) across what look like distinct
logical values. Rather than "fixing" the layout, every model encoder in this editor writes
fields in the *exact* order and offsets the JAR uses, pinned by golden byte-string tests, so
existing device firmware — which has only ever seen the JAR's byte layout — keeps working.

## Original bugs we don't reproduce

Found by running the original classes ([RE_NOTES.md](RE_NOTES.md)). In each case ours writes what the
original evidently intended:

- **`Config.SetExpType`** range-checks the pedal number instead of the value, so pedal 4's type can
  never be changed. Ours sets all four.
- **`Config.SetDeviceTypes`** corrupts odd positions. The original's own screens never call it.
- **`Song.setPresetTempoOverride`** builds the new byte from the wrong field (`config[1]` instead of
  `config2[0]`), copying unrelated flags into it. Ours changes only the one bit.
- **`ClearIASwitch`** leaves the OFF messages in place. Our blank record clears both banks.

## Values are repaired on edit, not on load

The original silently rewrites out-of-range bytes as it loads a record: a preset tempo under 31
becomes 100, unused MIDI cells become `70 00 00`. We show the same value but leave the stored bytes
alone until you edit the field, so opening and saving a file never changes it.

## Replies are checked

The original accepts any reply of the right size: a damaged one, or a different record from the one it
asked for, is stored without a word. Ours asks again. A reply with a bad checksum is accepted only if
the same bytes arrive twice, in case real units compute some checksums differently from the editor.

## Config is sent under the ID it arrived with

The original puts Config's own Sysex ID setting in that message's header, so after changing the setting
it sends to the *new* ID. Ours keeps the ID the record came with. With the default of 127 they agree.

## Config's two stray bytes

The original's Config buffer is two bytes too long, so files it saved have `00 00` after that
record's `F7`. We accept them and leave them out when saving.

## Preset Sorter keeps songs pointing at the same preset

The original's PRESET SORTER moves presets but not the Song slots that refer to them, so sorting
silently changes what your songs play. Ours rewrites the slots. Its "Insert & Shift Down" and
"Delete & Shift Up" buttons are left out, because each one drops or duplicates a preset.

## No blank Global record

The original can create Global settings from nothing. We don't, because that record carries
expression-pedal calibration, and sending an invented one could wipe a real unit's calibration.
