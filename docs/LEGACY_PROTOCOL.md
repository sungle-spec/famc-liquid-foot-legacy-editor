# Liquid Foot Pro / Junior — legacy sysex protocol

Reverse-engineered from the decompiled 2013 `Liquid-Foot.jar` editor
(`reference/jar_decompiled/liquidfoot/*.java`, not committed — see `.gitignore`) and verified
byte-exact against a real device backup, `reference/dumps/Pro 12-30-2009.syx` (372 messages).
Neither manual (`LiquidFoot_PRO_v190.pdf`, `LiquidFoot_JR_v158b.pdf`) documents this format —
both explicitly say "MIDI MESSAGE TABLE: to be created." The JAR is the only spec.

This is the direct ancestor of the [Liquid Foot+ protocol](https://github.com/sungle-spec/famc-liquid-foot-usb-editor/blob/main/docs/LF_PROTOCOL.md):
same frame shape, minus a trailing checksum LF+ later dropped.

## Frame shape

```
F0 00 00 <ID> 00 <TYPE> <SUB> <NUM...> <LEN:2 nibbles> <nibble data> <CHECKSUM:4 nibbles> F7
```

- `F0` sysex start, `F7` sysex end.
- `00 00` — fixed, always zero.
- `<ID>` — device sysex ID, one raw byte, default `0x7F` (127), user-configurable on the device
  (Global menu). Requests and dumps must use the device's current ID.
- `00` — fixed, always zero.
- `<TYPE>` — record type / opcode byte (see table below). Differs between a **dump** (record
  data) and a **request** (ask the device for a record) — see "Request opcodes."
- `<SUB>` — `01` in dumps (record data), `02` in requests.
- `<NUM...>` — record number, width and encoding vary per type (nibble-encoded across 1, 2, or
  4 nibbles; some types have no record number at all). See per-type table.
- `<LEN:2 nibbles>` — payload length in **values** (not bytes): number of decoded payload
  bytes, encoded as `hi nibble, lo nibble` (`v = (hi<<4) | lo`).
- `<nibble data>` — the payload, **nibble-encoded**: every logical byte becomes two wire bytes,
  high nibble then low nibble (`hi = (v>>4)&0xF`, `lo = v&0xF`). So payload wire length =
  `2 * LEN`.
- `<CHECKSUM:4 nibbles>` — additive checksum, see below. **Only in dumps, not in requests.**

### Nibble codec

```python
def nibbles_to_values(region: bytes) -> list[int]:
    return [(region[k] << 4) | (region[k + 1] & 0xF) for k in range(0, len(region) - 1, 2)]

def values_to_nibbles(values: list[int]) -> bytearray:
    out = bytearray()
    for v in values:
        out.append((v >> 4) & 0xF)
        out.append(v & 0xF)
    return out
```

### Checksum

An additive sum over **every nibble byte emitted for the payload** (i.e. `sum(values_to_nibbles(values))`
— the record-number nibbles are **not** included), stored as 4 nibbles, big-endian, immediately
before the trailing `F7`:

```python
def checksum4(nibble_payload: bytes) -> bytes:
    total = sum(nibble_payload) & 0xFFFF
    return bytes([(total >> 12) & 0xF, (total >> 8) & 0xF, (total >> 4) & 0xF, total & 0xF])
```

Source: `Preset.java` `SetToSysex()` (~L598–602), `Song.java` (~L411–415), `Config.java`
(~L1124–1128), `SysexMSG.java` (~L225–229) — all identical scheme.

## Per-type header layout (dumps)

| Type | Name | Wire size | Count | Record-number | Recnum off | Payload off |
|---|---|---|---|---|---|---|
| 1 | Preset | 278 | 252 | 4 nibbles | 7–10 | 13 |
| 2 | Song | 167 (legacy 99-byte variant also accepted) | 100 | raw byte | 7 | 10 |
| 3 | IASwitch | 277 | 64 | raw byte | 7 | 10 |
| 4 | Config | 524 | 1 (no record number) | — | — | 9 |
| 5 | Setlist | 89 | 20 | raw byte | 7 | 10 |
| 6 | SysexMsg | 84 | 140 | 2 nibbles | 7–8 | 11 |

`LEN` (the 2-nibble value-count field) sits immediately before the payload in every case;
`payload_off = LEN_field_off + 2`. Total wire length = `payload_off + 2*LEN + 4 (checksum) + 1 (F7)`.

The 99-byte Song variant omits `midiOn`/`songtemp`/`config2` (older firmware save format,
`n6==42` in the JAR); both sizes must be accepted on load, and an unedited record of either
size must re-save at its original size (never silently upgraded).

## Request opcodes

Requests use the same frame shape with `<SUB>=02` and **no checksum**:

```
F0 00 00 <ID> 00 <OP> 02 <n:4 nibbles> F7
```

| Request | `OP` (byte 5) | Expected reply TYPE | Reply size |
|---|---|---|---|
| Get SysexMsg | 9 | 6 | 84 |
| Get Preset | 10 | 1 | 278 |
| Get Song | 11 | 2 | 167 (or legacy 99) |
| Get IASwitch | 12 | 3 | 277 |
| Get Setlist | 13 | 5 | 89 |
| Get Config | 14 | 4 | 524 |
| Connection test | 15 | — (version reply) | 17 |

Source: `MidiFootController.java` `SendMsg(int cmd, int n2)` (~L776–845).

**Connection test reply** (17 bytes, not the dump frame shape):
`[4]` = firmware version major, `[5]` = firmware version minor, `[9]` = model flag
(`0` = Pro, `5` = Junior). `actualFirmwareVer = reply[4]*100 + reply[5]`.
**Firmware ≥ 1.30 is required for partial (per-record) dumps** (`NEEDED_FIRMWARE_MIN = 130`).

**Preset selection is not sysex** — it's a MIDI Bank-Select (CC#0) + Program Change on the
configured MIDI channel: `bank = n // 128` (CC0 value), `pc = n % 128` (Program Change value),
where `n` is the 0-based preset number.

## Timing (no ACK protocol)

Writes are fire-and-forget — the device never acknowledges a write. The JAR paces sends to
avoid overrunning the device's input buffer:

- **20 ms** sleep before every sysex send (`SendMsg(byte[])`, ~L761–774).
- **~100 ms** (user-configurable, `GlobalConfig.Delay_Save_Pause`, 0–200 ms) between records in
  a bulk write.

Reads are poll-based: send the request, then poll `MyReceiver`'s message queue every 10 ms up
to a type-specific attempt budget (~70 for Preset/IASwitch, ~40 for Config/Song/SysexMsg, ~110
for the connection test), discard all but the last reply if several arrived, and treat "queue
still empty after budget" as no-reply (one retry for a single preset load).

## `.syx` file format

A `.syx` backup is a **flat concatenation of dump frames** — no wrapper, no index. The loader
scans for `F0 ... F7` runs and **dispatches purely by total message length** (278→Preset,
167 or 99→Song, 277→IASwitch, 89→Setlist, 84→SysexMsg, 524→Config), independent of the `TYPE`
byte (which is cross-checked, not relied on). Save order is preset→song→setlist→IASwitch→
sysexmsg→config, matching the JAR's `SaveSysexFile()`; this editor never reorders records.

## Data model summary

See `lflegacy/model/*.py` for full field-level offsets (each cites its JAR source line).
Record counts and top-level shape are identical between Pro and Junior — the only difference
is which physical controls exist to reach them; Junior detection is the connection-test model
flag, and the editor uses it only to adjust which UI elements are shown.

## Contributing real-world data

The IA-Switch, Config, and SysexMsg codecs — and the whole comms/protocol module — have never
been checked against a real device or a real dump containing those record types (the only
available dump predates them being saved). If you have a Liquid Foot Pro or Junior, a fresh
`.syx` bulk-dump from the device (Utility menu → Bulk Dump) or a MIDI capture of a session with
the original Java editor would directly validate or correct this document.
