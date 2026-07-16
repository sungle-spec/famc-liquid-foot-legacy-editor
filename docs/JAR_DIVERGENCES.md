# Divergences from the original Java editor

The original 2013 `Liquid-Foot.jar` editor has a few bugs in its decompiled source. Policy:
**parse correctly, emit device-compatible bytes, document every divergence here.** A device
that has been receiving the JAR's (buggy) output for a decade should keep receiving
bit-identical output from this editor by default; the corrected behaviour is available but
never silently on by default where it would change wire bytes.

## IA-Switch name never parsed from sysex

`IASwitch.java SetFromSysex()` (~L334–376) never reads the 16-byte name field out of an
incoming dump — every loaded IA-Switch keeps the placeholder `"NO SWITCH NAME  "` regardless
of what's actually in the record. `SetToSysex()` does emit a name field at a fixed offset, so
the data exists on the wire; the JAR simply throws it away on read.

**This editor:** parses the name field on load (recovers data the JAR discarded) and emits it
at the identical offset on save. Net effect: this editor round-trips IA-Switch names that the
original editor silently ignored; wire bytes are unaffected either way since the JAR's own
`SetToSysex` already wrote that offset correctly.

## SysexMSG `sysexdatalength` write bug

`SysexMSG.java` (~L150–174) has a copy-paste bug in the decoding loop where the intended
`sysexdatalength` byte is instead written into `sysexlink`, so the parsed link byte is
unreliable in the reference implementation.

**This editor:** decodes both fields to their *correct* semantic slots by default. An encoder
flag `jar_compat=True` reproduces the JAR's original (buggy) on-wire byte placement for anyone
who needs bit-identical output against the reference implementation's own behaviour; default
encoding is the corrected mapping. Since we have no real SysexMsg dump to confirm which
placement real firmware actually expects, treat this as **unverified** — see
[LEGACY_PROTOCOL.md](LEGACY_PROTOCOL.md#contributing-real-world-data).

## `SetToSysex` field-emit order preserved everywhere

Several JAR encoders reuse scratch fields (e.g. `config[1]`) across what look like distinct
logical values. Rather than "fixing" the layout, every model encoder in this editor writes
fields in the *exact* order and offsets the JAR uses, pinned by golden byte-string tests, so
existing device firmware — which has only ever seen the JAR's byte layout — keeps working.
