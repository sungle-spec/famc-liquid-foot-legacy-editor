# Reverse-engineering notes

How the original editor was analysed, what that settled, and how to repeat it. The wire format
itself is in [LEGACY_PROTOCOL.md](LEGACY_PROTOCOL.md); deliberate differences are in
[JAR_DIVERGENCES.md](JAR_DIVERGENCES.md).

## The target

`Liquid-Foot.jar`, editor v1.10, dated 2013-04-12, 544,569 bytes, SHA-256
`da0ab24ddd4102c9465ca3fdc272462d1f9512cb7875c58ac0cb94989cce7614`. It is FAMC's software and is not
in this repo. Work before December 2026 used only its decompiled `.java` text, which lacks the
`resources/*.properties` files holding every label and tooltip. Several labels had been guessed.

## Tools

| Tool | Used for | Result |
|---|---|---|
| [REA](https://github.com/morluto/rea) 6.8.0 | Inventory and hashing of the JAR | 318 entries fingerprinted. **REA cannot go further here:** `decompile`/`analyze` reject archives ("Ghidra v1 imports executable targets, not archive targets") and `inspect-artifact` rejects `.class` files |
| CFR 0.152 | Decompiled source | The reference for "why" |
| The JAR's resource bundles | Labels, tooltips, ranges | Corrected the guessed wording |
| **Running the original classes** (`scripts/oracle/`) | Field-by-field comparison | The decisive check, below |

## The oracle

`scripts/oracle/Oracle.java` loads the original's own `Preset`, `Song`, `IASwitch`, `Config`,
`Setlist` and `SysexMSG` classes, feeds them sysex, and reports what every getter returns and what
bytes every setter produces. No window and no MIDI device is opened. `compare.py` runs the same
input through our model:

```bash
python scripts/oracle/compare.py --jar Liquid-Foot.jar --java-home "$JAVA_HOME" --dump backup.syx
```

Result: **11,769 checks over 360 random and 372 real records, 0 mismatches.** The answers for the
synthetic records are saved in `tests/fixtures/oracle_vectors.json`, so `tests/test_oracle.py`
repeats the comparison in CI without the JAR.

What this does and doesn't show: our model agrees with FAMC's *editor*. It says nothing about how
the *firmware* behaves, and nothing here has been run against a real unit.

## The simulated pedal

`scripts/oracle/compare_midi.py` runs the original's `MidiFootController`, unmodified, and our protocol
layer against the same simulated pedal (`tests/simulated_pedal.py`):

```bash
python scripts/oracle/compare_midi.py --jar Liquid-Foot.jar --java-home "$JAVA_HOME"
```

The original gets a stand-in for Java's MIDI layer (`scripts/oracle/patch/`), so it can't reach a real
port. Ours goes through real operating-system virtual ports. **75 comparisons, 0 differences**:
connecting, reading and writing records of all six types, and selecting presets.

The pedal is built from what the original editor expects. It shows that both editors talk alike and
that ours copes with trouble, not how real firmware responds. `tests/test_simulated_pedal.py` runs our
half in CI.

## What it found in v0.1.0

| Problem | Effect |
|---|---|
| Song and Set List slots were off by one | Stored 0 means record **1**. We showed "(none)", and picking a name stored the next record's number |
| MIDI Thru was inverted | Stored 0 means thru **allowed** |
| "Show OFF as Red" was mislabelled | It is "Shut RED LEDS OFF" |
| Tuner sources were in the wrong order | They are Liquid-Tracks, G-Major, AXE-FX |
| Pedal types 3-5 were refused | One Shot, Broadcast and IA Trigger are valid |
| PC # ignored the target device | AXE-FX (0-383) and ECLIPSE (0-999) use both data bytes; the display-offset checkbox shifts the shown number |
| SYSEX BLK's message number was off by one | Shown 1-140, stored 0-139 |
| Selecting a preset sent garbage (v0.1.1 too, but no screen used it) | Program Change was wrapped as sysex |
| Module detection was reported as impossible | It comes from bytes 6-8 of the connection-test reply, not from Config |

## Open

- How the firmware interprets IA-Switch, Config and Sysex records. This needs a real dump or a unit.
- `attachments`, `expressionExtended`, `globalIAStates` in Config: stored and preserved, but the
  original editor never shows or changes them.
- The original's Sync menu ("Send Sync Info", "Concert Mode") has labels but no protocol code.
