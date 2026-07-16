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
switches are identified by number only (1–64), as the manuals' front-panel UI implies.

**This editor:** does not model an IA-Switch name at all — `model/iaswitch.py` has no `name`
property. Any switch-naming UI (if added later) must be editor-local metadata, not something
sent to or read from the device.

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

## Module-detection bits (Liquid-Foot Modules tab) are not wired

The original editor's "Add-on Modules Detected" / "Internal Function Detection" checklists
(`isBaseModule()`, `isLiteExtensionCode()`, the individual add-on flags, ...) read from JAR
fields (`G_BaseModule`, etc.) that are populated from raw byte offsets in `Config.SetFromSysex`
distinct from the nibble-decoded `G_Attachments[4]` block we mapped to `values[165:169]`
(`ATTACHMENTS_OFF`). We could not confirm which bit of which field corresponds to which
checkbox without a real device or dump containing populated attachment data (the reference
corpus predates any Config record at all). Rather than guess and risk showing fabricated
hardware-detection results, `lflegacy/ui/tabs/modules_tab.py` renders the original's exact
checklist layout but leaves every checkbox disabled and unchecked; only "Firmware Detected"
(`fw_ver_major`/`fw_ver_minor`, independently confirmed) is populated. If you have a real dump
with a non-empty Config record's attachments bytes, it would let us map these properly.
