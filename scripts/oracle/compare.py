#!/usr/bin/env python3
"""Differential test: our typed model vs. the original editor's own Java classes.

    python scripts/oracle/compare.py --jar Liquid-Foot.jar --java-home /path/to/jdk \
        [--dump backup.syx] [--write tests/fixtures/oracle_vectors.json]

Nothing here needs a device or a GUI. `--write` saves synthetic golden vectors so the
comparison keeps running in CI (tests/test_oracle.py), where the proprietary JAR is absent.
See scripts/oracle/README.md.
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lflegacy.codec.dump import Dump  # noqa: E402
from lflegacy.codec.frame import Frame  # noqa: E402
from lflegacy.model.blank import blank_values  # noqa: E402
from tests.oracle_map import CLEAR, GETTERS, JAVA_CLASS, VALUE_COUNT, SetterCase, canonical, read_getters, setter_cases  # noqa: E402


def run_oracle(java_home: Path, jar: Path, lines: list[str]) -> list[str]:
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([java_home / "bin/javac", "-d", tmp, here / "Oracle.java"], check=True)
        proc = subprocess.run(
            [java_home / "bin/java", "-Djava.awt.headless=true", "-cp", f"{tmp}:{jar}", "Oracle"],
            input="\n".join(lines) + "\n", capture_output=True, text=True, check=True, timeout=120,
        )
    out = proc.stdout.splitlines()
    if len(out) != len(lines):
        raise RuntimeError(f"oracle answered {len(out)} of {len(lines)} commands\n{proc.stderr[:2000]}")
    return out


def random_frames(seed: int, per_type: int) -> list[Frame]:
    rng = random.Random(seed)
    return [
        Frame.new(t, 0, [rng.randrange(256) for _ in range(n)])
        for t, n in VALUE_COUNT.items() for _ in range(per_type)
    ]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jar", type=Path, required=True)
    ap.add_argument("--java-home", type=Path, required=True)
    ap.add_argument("--dump", type=Path)
    ap.add_argument("--write", type=Path)
    ap.add_argument("--per-type", type=int, default=60)
    args = ap.parse_args()

    synth = random_frames(20130412, args.per_type)
    real = [f for f in Dump.load(args.dump).frames if isinstance(f, Frame)] if args.dump else []
    frames = synth + real
    lines = [f"G {JAVA_CLASS[f.type]} {f.to_bytes().hex()}" for f in frames]
    cases = [c for f in synth[:: max(1, args.per_type // 4)] for c in setter_cases(f)]
    lines += [f"S {JAVA_CLASS[c.frame.type]} {c.frame.to_bytes().hex()} {c.java}" for c in cases]
    blanks = [SetterCase(Frame.new(t, 0, [0] * VALUE_COUNT[t]), "blank", j, ()) for t, j in CLEAR.items()]
    lines += [f"S {JAVA_CLASS[c.frame.type]} {c.frame.to_bytes().hex()} {c.java}" for c in blanks]
    out = run_oracle(args.java_home, args.jar, lines)

    bad: dict[str, str] = {}
    checks = 0
    vectors = []
    for i, f in enumerate(frames):
        java = json.loads(out[i])
        ours = read_getters(f)
        for name, want in GETTERS[f.type].items():
            checks += 1
            got_java = want.project(java[want.java])
            if ours[name] != got_java:
                bad.setdefault(f"get {JAVA_CLASS[f.type]}.{name}", f"ours={ours[name]!r} original={got_java!r}")
        if i < len(synth) and i % args.per_type < 3:
            vectors.append({"type": f.type, "values": bytes(f.values).hex(),
                            "expect": {n: g.project(java[g.java]) for n, g in GETTERS[f.type].items()}})
    setters = []
    for c, res in zip(cases, out[len(frames):]):
        checks += 1
        if res.startswith("!"):
            bad.setdefault(f"set {c.name}", res)
            continue
        want = c.payload(bytes.fromhex(res))
        got = c.apply()
        if got != want:
            diff = [(i, a, b) for i, (a, b) in enumerate(zip(got, want)) if a != b]
            bad.setdefault(f"set {JAVA_CLASS[c.frame.type]}.{c.name}", f"(index, ours, original)={diff[:6]}")
        setters.append({"type": c.frame.type, "values": bytes(c.frame.values).hex(),
                        "set": c.name, "args": c.args, "expect": bytes(want).hex()})
    blank_vectors = {}
    for c, res in zip(blanks, out[len(frames) + len(cases):]):
        checks += 1
        t = c.frame.type
        want = c.payload(bytes.fromhex(res))
        if canonical(t, blank_values(t)) != want:
            bad[f"blank {JAVA_CLASS[t]}"] = f"ours={bytes(blank_values(t)).hex()} original={bytes(want).hex()}"
        blank_vectors[str(t)] = bytes(want).hex()
    print(f"{checks} checks over {len(synth)} random + {len(real)} real records; {len(bad)} mismatching fields")
    for k, v in sorted(bad.items()):
        print("  MISMATCH", k, v[:260])
    if args.write:
        seen, keep = set(), []
        for s in setters:
            key = (s["type"], s["set"], json.dumps(s["args"]))
            if key not in seen:
                seen.add(key)
                keep.append(s)
        args.write.write_text(json.dumps({"get": vectors, "set": keep, "blank": blank_vectors}, indent=0) + "\n")
        print("wrote", args.write, args.write.stat().st_size, "bytes")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
