"""Firmware image validation and send tests. No real firmware sample exists for this device
family (see docs/FIRMWARE_LOADER.md) -- these exercise the generic sysex-envelope checks and
the send mechanics against FakeTransport, not any claim about real firmware genuineness."""
from __future__ import annotations

from lflegacy import firmware as F

from .fake_transport import FakeTransport


def _write(tmp_path, name: str, data: bytes):
    p = tmp_path / name
    p.write_bytes(data)
    return p


def _plausible_image(size: int = 512) -> bytes:
    # F0 <nibble-ish body> F7, all body bytes <= 0x7F and mostly <= 0x0F.
    body = bytes((i % 0x10) for i in range(size - 2))
    return bytes([0xF0]) + body + bytes([0xF7])


def test_validate_image_accepts_plausible_sysex(tmp_path):
    path = _write(tmp_path, "fw.syx", _plausible_image())
    rep = F.validate_image(path)
    assert rep.frame_ok is True
    assert rep.data_bytes_ok is True
    assert rep.is_plausible is True
    assert rep.errors == []
    assert any("no known-hash database" in w for w in rep.warnings)


def test_validate_image_rejects_too_small(tmp_path):
    path = _write(tmp_path, "tiny.syx", bytes([0xF0, 0xF7]))
    rep = F.validate_image(path)
    assert rep.is_plausible is False
    assert any("too small" in e for e in rep.errors)


def test_validate_image_rejects_missing_start_byte(tmp_path):
    body = _plausible_image()
    corrupt = bytes([0x00]) + body[1:]
    path = _write(tmp_path, "bad_start.syx", corrupt)
    rep = F.validate_image(path)
    assert rep.frame_ok is False
    assert any("F0" in e for e in rep.errors)


def test_validate_image_rejects_multiple_f7(tmp_path):
    data = bytearray(_plausible_image())
    data[10] = 0xF7  # inject a stray terminator mid-payload
    path = _write(tmp_path, "multi_f7.syx", bytes(data))
    rep = F.validate_image(path)
    assert rep.frame_ok is False
    assert any("single sysex frame" in e for e in rep.errors)


def test_validate_image_rejects_invalid_data_bytes(tmp_path):
    data = bytearray(_plausible_image())
    data[5] = 0xFF  # not a valid MIDI data byte and not F0/F7
    # keep it a single frame: F0 ... F7 with an out-of-range byte in the middle
    path = _write(tmp_path, "bad_data.syx", bytes(data))
    rep = F.validate_image(path)
    assert rep.frame_ok is True  # only one F0 and one F7
    assert rep.data_bytes_ok is False
    assert any(">0x7F" in e for e in rep.errors)


def test_validate_image_warns_on_non_nibble_payload(tmp_path):
    # Body bytes mostly > 0x0F but still <= 0x7F: valid sysex, but not nibble-encoded.
    body = bytes([0x50] * 500)
    data = bytes([0xF0]) + body + bytes([0xF7])
    path = _write(tmp_path, "nonnibble.syx", data)
    rep = F.validate_image(path)
    assert rep.is_plausible is True
    assert any("nibble-encoded" in w for w in rep.warnings)


def test_validate_image_missing_file():
    rep = F.validate_image("/nonexistent/path/fw.syx")
    assert rep.is_plausible is False
    assert any("cannot read file" in e for e in rep.errors)


def test_estimate_seconds_scales_with_size():
    small = F.estimate_seconds(3125)
    large = F.estimate_seconds(31250)
    assert abs(large - small * 10) < 1e-6


def test_send_firmware_sends_exact_bytes(tmp_path):
    transport = FakeTransport()
    image = _plausible_image(300)
    rep = F.validate_image(_write(tmp_path, "fw.syx", image))
    log = F.SessionLog(log_dir=tmp_path / "logs")
    result = F.send_firmware(
        transport, image, rep, log, pre_send_delay=0, min_settle=0, settle_grace=0, on_progress=None
    )
    assert transport.sent == [image]
    assert "seconds" in result
    log.close()
    assert log.path.exists()
    contents = log.path.read_text()
    assert "SEND begin" in contents
    assert "SEND complete" in contents


def test_send_firmware_calls_progress_callback(tmp_path):
    transport = FakeTransport()
    image = _plausible_image(300)
    rep = F.validate_image(_write(tmp_path, "fw.syx", image))
    log = F.SessionLog(log_dir=tmp_path / "logs")
    ticks = []
    F.send_firmware(
        transport, image, rep, log, pre_send_delay=0, min_settle=0, settle_grace=0,
        on_progress=lambda elapsed, est: ticks.append((elapsed, est)),
    )
    log.close()
    assert len(ticks) >= 1


def test_inhibit_sleep_context_manager_does_not_raise():
    with F.inhibit_sleep():
        pass
