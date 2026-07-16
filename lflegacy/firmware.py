"""Firmware image validation and sending for the legacy Liquid Foot Pro/Junior.

**This has meaningfully weaker safety guarantees than the sibling famc-liquid-foot-usb-editor
project's `lffirmware` tool, and that difference is load-bearing, not cosmetic:**

- LF+'s loader validates every image against a SHA-256 allowlist of 241 known-genuine FAMC
  firmware releases, and knows the LF+ firmware header byte-for-byte (`F0 00 00 7C 08 06`).
  Neither exists for this device family: no legacy (pre-"LF+") firmware file of any kind
  turned up anywhere in the reference material this project was built from (searched
  exhaustively -- see docs/FIRMWARE_LOADER.md). There is nothing to check a candidate image
  against except generic MIDI sysex framing rules.
- The decompiled JAR's own firmware sender (`MidiFootController.SendFirmwareSysexFile`,
  ~L959) does no validation whatsoever -- it reads a file and sends the raw bytes. This
  module reproduces that transmission exactly, plus the generic envelope checks below, which
  is genuinely all that's possible without a real sample to learn the true framing from.

Do not treat `validate_image()` passing as "this is safe to flash." It only means "this file
is a syntactically plausible MIDI sysex message." Whether its *contents* are genuine,
correct-model Liquid Foot firmware is something only the person with the file can know.
"""
from __future__ import annotations

import datetime
import pathlib
import platform
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Callable

from .codec.frame import SYSEX_END, SYSEX_START
from .comms.transport import Transport

MIDI_DIN_BYTES_PER_SEC = 31250 / 10  # 31.25 kbaud, 10 bits per byte on the wire -- same
# physical link class as LF+'s DIN path; see lffirmware/send.py for the origin of this figure.

MIN_PLAUSIBLE_SIZE = 256  # just "not empty/truncated"; we don't know a real minimum


@dataclass
class ImageReport:
    path: str
    size: int = 0
    sha256: str = ""
    frame_ok: bool = False  # exactly one F0..F7 sysex frame
    data_bytes_ok: bool = False  # every payload byte is valid sysex data (<= 0x7F)
    nibble_fraction: float = 0.0  # what fraction of payload bytes look nibble-encoded (0-0xF)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_plausible(self) -> bool:
        """Structurally valid MIDI sysex. NOT a claim of genuineness -- see module docstring."""
        return self.frame_ok and self.data_bytes_ok and not self.errors


def validate_image(path: str | pathlib.Path) -> ImageReport:
    import hashlib

    p = pathlib.Path(path)
    rep = ImageReport(path=str(p))
    try:
        data = p.read_bytes()
    except OSError as exc:
        rep.errors.append(f"cannot read file: {exc}")
        return rep

    rep.size = len(data)
    rep.sha256 = hashlib.sha256(data).hexdigest()

    if rep.size < MIN_PLAUSIBLE_SIZE:
        rep.errors.append(f"file is only {rep.size} bytes -- too small to be firmware")
        return rep
    if data[0] != SYSEX_START:
        rep.errors.append("does not start with F0 (sysex start)")
    if data[-1] != SYSEX_END or data.count(SYSEX_END) != 1:
        rep.errors.append("not a single sysex frame (expected exactly one F7, at the end)")
    rep.frame_ok = not rep.errors

    body = data[1:-1] if rep.frame_ok else b""
    if body:
        bad = sum(b > 0x7F for b in body)
        rep.data_bytes_ok = bad == 0
        if bad:
            rep.errors.append(f"{bad} payload bytes are not valid MIDI data bytes (>0x7F)")
        rep.nibble_fraction = sum(b <= 0x0F for b in body) / len(body)
        if rep.nibble_fraction <= 0.99:
            rep.warnings.append(
                "payload does not look nibble-encoded like this device's other sysex traffic "
                "-- unconfirmed for firmware specifically, so this is a warning, not an error"
            )

    rep.warnings.append(
        "no known-hash database exists for this device family -- this file's identity and "
        "genuineness cannot be verified by this tool. You are responsible for knowing it is "
        "real, correct-model Liquid Foot Pro/Junior firmware."
    )
    return rep


def describe(rep: ImageReport) -> str:
    lines = [f"file    : {rep.path}", f"size    : {rep.size:,} bytes", f"sha256  : {rep.sha256}"]
    lines.append("plausible sysex envelope: YES" if rep.is_plausible else "plausible sysex envelope: NO")
    for e in rep.errors:
        lines.append(f"error   : {e}")
    for w in rep.warnings:
        lines.append(f"warning : {w}")
    return "\n".join(lines)


def estimate_seconds(size: int) -> float:
    return size / MIDI_DIN_BYTES_PER_SEC


@contextmanager
def inhibit_sleep():
    """Keep the machine awake for the duration of the send. A sleeping laptop mid-flash is a
    guaranteed brick -- fight it on every OS, best-effort. Ported from the sibling project's
    lffirmware/send.py."""
    system = platform.system()
    proc = None
    old_state = None
    try:
        if system == "Darwin":
            proc = subprocess.Popen(["caffeinate", "-dimsu"])
        elif system == "Windows":
            import ctypes

            ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2
            old_state = ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
        elif system == "Linux":
            try:
                proc = subprocess.Popen(
                    [
                        "systemd-inhibit", "--what=sleep:idle",
                        "--why=Liquid Foot firmware flash in progress", "sleep", "infinity",
                    ]
                )
            except FileNotFoundError:
                pass
        yield
    finally:
        if proc:
            proc.terminate()
        if old_state is not None:
            import ctypes

            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)


class SessionLog:
    """Timestamped log file for a flash attempt -- keep it regardless of outcome."""

    def __init__(self, log_dir: str | pathlib.Path | None = None):
        d = pathlib.Path(log_dir) if log_dir else pathlib.Path.home() / "LFLegacyFirmware-logs"
        d.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.path = d / f"lflegacy-firmware-{stamp}.log"
        self._f = self.path.open("w")
        from . import __version__

        self.write(
            f"LF Legacy Editor {__version__} firmware send -- {platform.platform()} "
            f"python {sys.version.split()[0]}"
        )

    def write(self, line: str) -> None:
        stamp = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self._f.write(f"[{stamp}] {line}\n")
        self._f.flush()

    def close(self) -> None:
        self._f.close()


ProgressCB = Callable[[float, float], None]  # (elapsed_seconds, estimated_seconds) -> None


def send_firmware(
    transport: Transport,
    image: bytes,
    rep: ImageReport,
    log: SessionLog,
    *,
    pre_send_delay: float = 0.02,
    min_settle: float = 5.0,
    settle_grace: float = 10.0,
    on_progress: ProgressCB | None = None,
) -> dict:
    """Send `image` as one sysex message -- exactly what the decompiled JAR's
    SendFirmwareSysexFile does (a single javax.sound.midi SysexMessage, no app-level
    chunking, no ACK). The MIDI interface/driver does the pacing; the device-side DIN link
    is the fixed 31.25 kbaud bottleneck. Takes a `Transport` (this project's MIDI
    abstraction, see comms/transport.py) so it's testable against FakeTransport.

    Returns a result dict (also fully logged). This function blocks for the duration of the
    send plus a settle window -- call it from a background thread for a responsive UI (see
    ui/firmware_dialog.py).
    """
    import threading

    est = estimate_seconds(len(image))
    log.write(f"image: {rep.path}")
    log.write(f"sha256={rep.sha256} size={rep.size} identity=UNVERIFIED (no known-hash database)")
    log.write(f"estimated DIN transfer time {est:.0f}s")

    stop = threading.Event()

    def _tick():
        t0 = time.monotonic()
        while not stop.is_set():
            if on_progress:
                on_progress(time.monotonic() - t0, est)
            stop.wait(0.5)

    ticker = threading.Thread(target=_tick, daemon=True)
    ticker.start()
    log.write("SEND begin (single sysex message -- do not disconnect or power off)")
    t0 = time.monotonic()
    try:
        with inhibit_sleep():
            time.sleep(pre_send_delay)
            transport.send(image)
            elapsed = time.monotonic() - t0
            log.write(
                f"SEND returned after {elapsed:.1f}s (driver may still be draining its "
                f"buffer -- keep everything connected)"
            )
            settle = max(min_settle, est - elapsed + settle_grace)
            log.write(f"settle wait {settle:.0f}s")
            time.sleep(settle)
    finally:
        stop.set()
        ticker.join(timeout=1)

    total = time.monotonic() - t0
    log.write(f"SEND complete -- total {total:.1f}s")
    log.write("now watch the device -- it should program itself and restart")
    return {"seconds": total, "log": str(log.path)}
