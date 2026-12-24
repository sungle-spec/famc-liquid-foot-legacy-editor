#!/usr/bin/env python3
"""Run the original editor's MIDI code and ours against the same simulated pedal and compare
every message sent, plus what each does when the pedal misbehaves.

    python scripts/oracle/compare_midi.py --jar Liquid-Foot.jar --java-home /path/to/jdk

The original runs with Java's MIDI layer replaced (scripts/oracle/patch), so it can't reach a real
port. Ours runs over real operating-system virtual MIDI ports where available."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lflegacy.codec.frame import TYPE_LAYOUT, Frame  # noqa: E402
from lflegacy.comms import protocol as P  # noqa: E402
from lflegacy.comms.errors import CommsError  # noqa: E402
from lflegacy.comms.transport import MidiTransport  # noqa: E402
from tests.oracle_map import JAVA_CLASS, canonical  # noqa: E402
from tests.simulated_pedal import SimulatedPedal  # noqa: E402
from tests.virtual_pedal import VirtualPedal  # noqa: E402

HERE = Path(__file__).resolve().parent


class Original:
    """The original editor in a JVM, wired to a SimulatedPedal."""

    def __init__(self, java_home: Path, jar: Path, build: Path, pedal: SimulatedPedal):
        self.pedal = pedal
        self.proc = subprocess.Popen(
            [java_home / "bin/java", "-Djava.awt.headless=true",
             f"--patch-module=java.desktop={build / 'patch'}", "-cp", f"{build / 'main'}:{jar}", "MidiOracle"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, cwd=build,
        )
        self._until_return()

    def _write(self, line: str) -> None:
        self.proc.stdin.write(line + "\n")
        self.proc.stdin.flush()

    def _until_return(self) -> str:
        for line in self.proc.stdout:
            kind, _nanos, value = line.split(maxsplit=2)
            if kind == "RET":
                return value.strip()
            for reply in self.pedal.handle(bytes.fromhex(value)):
                self._write("RX " + reply.hex())
        raise RuntimeError("the original editor exited early")

    def call(self, *args) -> tuple[list[bytes], str, float]:
        self.pedal.received.clear()
        t0 = time.monotonic()
        self._write("CALL " + " ".join(map(str, args)))
        result = self._until_return()
        return list(self.pedal.received), result, time.monotonic() - t0

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait(timeout=10)


class Ours:
    """Our protocol layer over a real virtual MIDI port pair."""

    def __init__(self, pedal: SimulatedPedal):
        self.pedal = pedal
        self.port = VirtualPedal(pedal)
        self.t = MidiTransport(self.port.out_name, self.port.in_name)

    def call(self, kind: str, *args) -> tuple[list[bytes], str, float]:
        self.pedal.received.clear()
        t0 = time.monotonic()
        try:
            if kind == "connect":
                result = "ok" if P.connection_test(self.t) else "null"
            elif kind == "get":
                result = P.pull_record(self.t, P.OP_FOR_TYPE[args[0]], args[1]).to_bytes().hex()
            elif kind == "put":
                P.send_record(self.t, args[0])
                result = "null"
            else:
                P.select_preset(self.t, args[0], 0)
                result = "null"
        except CommsError as e:
            result = "!" + type(e).__name__
        elapsed = time.monotonic() - t0
        time.sleep(0.03)  # let the last message land
        return list(self.pedal.received), result, elapsed

    def close(self) -> None:
        self.t.close()
        self.port.close()


def tidy(msg: bytes) -> bytes:
    """Level the harmless repairs the original makes as it re-encodes (see oracle_map)."""
    if msg[0] != 0xF0 or msg[6] != 1:
        return msg
    if msg[-1] == 0:
        msg = msg.rstrip(b"\x00")  # Config's two stray bytes after F7
    f = Frame.parse(msg)
    return Frame.new(f.type, f.rec_num, canonical(f.type, f.values), dev_id=f.dev_id).to_bytes()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--jar", type=Path, required=True)
    ap.add_argument("--java-home", type=Path, required=True)
    a = ap.parse_args()
    bad = checks = 0

    def check(label: str, ok: bool, detail: str = "") -> None:
        nonlocal bad, checks
        checks += 1
        if not ok:
            bad += 1
            print("  DIFFERENT", label, detail[:300])

    with tempfile.TemporaryDirectory() as tmp:
        b = Path(tmp)
        jc = [a.java_home / "bin/javac", "-nowarn", f"--patch-module=java.desktop={HERE / 'patch'}"]
        subprocess.run([*jc, "-d", b / "patch", HERE / "patch/javax/sound/midi/MidiSystem.java"], check=True)
        subprocess.run([a.java_home / "bin/javac", "-nowarn", f"--patch-module=java.desktop={b / 'patch'}",
                        "-cp", a.jar, "-d", b / "main", HERE / "MidiOracle.java"], check=True)
        theirs, ours = SimulatedPedal.filled(), SimulatedPedal.filled()
        java, py = Original(a.java_home, a.jar, b, theirs), Ours(ours)

        sent_j, _, _ = java.call("connect")
        sent_p, _, _ = py.call("connect")
        check("connect", sent_j == sent_p, f"{sent_j} vs {sent_p}")

        for t, layout in TYPE_LAYOUT.items():
            for n in sorted({0, 1, layout.count // 2, min(128, layout.count - 1), layout.count - 1}):
                if n >= layout.count:
                    continue
                sj, rj, _ = java.call("get", JAVA_CLASS[t], n)
                sp, rp, _ = py.call("get", t, n)
                check(f"read request {JAVA_CLASS[t]} {n}", sj == sp, f"{[m.hex() for m in sj]} vs {[m.hex() for m in sp]}")
                check(f"read result {JAVA_CLASS[t]} {n}", tidy(bytes.fromhex(rj)) == tidy(bytes.fromhex(rp)))
                frame = Frame.new(t, n, list(ours.records[(t, n)].values))
                sj, _, _ = java.call("put", JAVA_CLASS[t], n, frame.to_bytes().hex())
                sp, _, _ = py.call("put", frame)
                check(f"write {JAVA_CLASS[t]} {n}", [tidy(m) for m in sj] == [tidy(m) for m in sp],
                      f"{[m.hex()[:60] for m in sj]} vs {[m.hex()[:60] for m in sp]}")
        for n in (0, 127, 128, 251):
            sj, _, _ = java.call("select", n + 1)
            sp, _, _ = py.call("select", n)
            check(f"select preset {n + 1}", sj == sp, f"{[m.hex() for m in sj]} vs {[m.hex() for m in sp]}")
        check("pedal accepted every write", theirs.rejected == ours.rejected == 0, f"{theirs.rejected} {ours.rejected}")

        print("Trouble (request count, seconds, outcome):")
        for label, fault in (("silent", "ignore"), ("bad checksum", "corrupt"), ("wrong record number", "misnumber")):
            for who, side, args in (("original", java, ("get", "Preset", 5)), ("ours", py, ("get", 1, 5))):
                setattr(side.pedal, fault, set(range(side.pedal._requests, side.pedal._requests + 99)))
                s, r, dt = side.call(*args)
                print(f"  {label:20} {who:9} {len(s)} {dt:5.2f}s  {r if len(r) < 40 else 'ACCEPTED'}")
                setattr(side.pedal, fault, set())
        java.close()
        py.close()
    print(f"{checks} comparisons, {bad} different")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
