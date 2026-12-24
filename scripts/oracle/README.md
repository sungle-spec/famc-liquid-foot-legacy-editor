# Original-editor oracle

Compares our record model with the original editor's own Java classes. Needs your own copy of
`Liquid-Foot.jar` and a JDK (tested with 25). Neither is needed to build, run or test the editor.

```bash
python scripts/oracle/compare.py --jar Liquid-Foot.jar --java-home "$JAVA_HOME"
```

Add `--dump file.syx` to include a real backup. After adding a field to `tests/oracle_map.py`, add
`--write tests/fixtures/oracle_vectors.json` to refresh the saved answers used by
`tests/test_oracle.py`. Only synthetic records are saved, never data from `--dump`.

`compare_midi.py` takes the same `--jar` and `--java-home` and compares MIDI traffic against a simulated
pedal. It needs macOS, or Linux with ALSA, for virtual MIDI ports.

Background and findings: [docs/RE_NOTES.md](../../docs/RE_NOTES.md).
