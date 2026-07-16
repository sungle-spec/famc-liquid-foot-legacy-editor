"""Golden-vector and property tests for lflegacy.codec.frame.

Golden hex strings below are lifted verbatim from reference/dumps/Pro 12-30-2009.syx
(preset 0 "Clean", song 0, setlist 0) -- real device bytes, not synthesized.
"""
from __future__ import annotations

import pytest

from lflegacy.codec.frame import (
    ChecksumError,
    Frame,
    FrameError,
    TYPE_LAYOUT,
    checksum4,
    int_to_nibbles,
    nibbles_to_int,
    nibbles_to_values,
    split_frames,
    values_to_nibbles,
)

PRESET0_HEX = "f000007f0001010000000008020403060c06050601060e020002000200020002000200020002000200020002000000000000000000000000000000000000000000000000000000000000000000070000000700000007000000070000000000000000000000070f070f070f070f00010604000000000c0f000000000904070f070f0c00000100000c010000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000007000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000010906f7"
SONG0_HEX = "f000007f00020100040c04020605070606050702060c0709020004080609060c060c0703020002000200060400000000000000000002000000020000000000000000000000050000000000000000000000000000000000000000000000000905000a070f070000000000070000000000070000000000070000000000000000000000000000000000000000000000000000000000000000000000000000000000000000010002f7"
SETLIST0_HEX = "f000007f00050100020505000702060907060601070406050200020303000300030102000200020002000000000000030309000400020100000f0005030e0009010702060001000a06030603060306030603000000000e0cf7"


def _b(hexstr: str) -> bytes:
    return bytes.fromhex(hexstr.replace("\n", "").replace(" ", ""))


# --- Nibble codec ---------------------------------------------------------------------


def test_nibbles_to_values_and_back():
    region = bytes([0x04, 0x03, 0x06, 0x0C])
    assert nibbles_to_values(region) == [0x43, 0x6C]
    assert bytes(values_to_nibbles([0x43, 0x6C])) == region


def test_nibbles_to_int_and_back():
    assert nibbles_to_int(bytes([0x00, 0x01, 0x09, 0x06])) == 406
    assert int_to_nibbles(406, 4) == bytes([0x00, 0x01, 0x09, 0x06])
    assert nibbles_to_int(int_to_nibbles(0xBEEF, 4)) == 0xBEEF


def test_checksum4_matches_real_preset():
    # Preset 0's payload nibbles sum to 406 on the real device (verified in docs/LEGACY_PROTOCOL.md).
    raw = _b(PRESET0_HEX)
    payload = raw[13:273]
    assert checksum4(payload) == bytes([0x00, 0x01, 0x09, 0x06])


# --- split_frames -----------------------------------------------------------------------


def test_split_frames_finds_all_three():
    data = _b(PRESET0_HEX) + _b(SONG0_HEX) + _b(SETLIST0_HEX)
    frames = split_frames(data)
    assert [len(f) for f in frames] == [278, 167, 89]


def test_split_frames_ignores_garbage_before_f0():
    data = b"\x01\x02\x03" + _b(SETLIST0_HEX)
    frames = split_frames(data)
    assert len(frames) == 1
    assert len(frames[0]) == 89


# --- Frame.parse golden vectors ----------------------------------------------------------


def test_parse_preset0_header_and_name():
    f = Frame.parse(_b(PRESET0_HEX))
    assert f.type == 1
    assert f.name == "Preset"
    assert f.sub == 0x01
    assert f.rec_num == 0
    assert f.dev_id == 0x7F
    assert f.variant == ""
    assert f.checksum_ok is True
    assert len(f.values) == 130
    name = bytes(f.values[:16]).decode("ascii")
    assert name.strip() == "Clean"


def test_parse_song0_header():
    f = Frame.parse(_b(SONG0_HEX))
    assert f.type == 2
    assert f.rec_num == 0
    assert f.variant == ""
    assert len(f.values) == 76
    assert f.checksum_ok is True


def test_parse_setlist0_header():
    f = Frame.parse(_b(SETLIST0_HEX))
    assert f.type == 5
    assert f.rec_num == 0
    assert len(f.values) == 37
    assert f.checksum_ok is True


@pytest.mark.parametrize(
    "hexstr,expected_len",
    [(PRESET0_HEX, 278), (SONG0_HEX, 167), (SETLIST0_HEX, 89)],
)
def test_parse_then_to_bytes_is_identity(hexstr, expected_len):
    raw = _b(hexstr)
    f = Frame.parse(raw)
    assert f.to_bytes() == raw
    assert len(raw) == expected_len


def test_edit_value_changes_only_expected_bytes_and_checksum():
    raw = _b(PRESET0_HEX)
    f = Frame.parse(raw)
    f.values[0] = ord("X")  # first char of the name
    out = f.to_bytes()
    assert out != raw
    assert len(out) == len(raw)
    # Header up to the payload is untouched.
    assert out[:13] == raw[:13]
    # Only the first two nibble bytes of the payload changed.
    assert out[13:15] == bytes(values_to_nibbles([ord("X")]))
    assert out[15:273] == raw[15:273]
    # Checksum was recomputed, not copied.
    assert out[273:277] != raw[273:277] or f.values == list(nibbles_to_values(raw[13:273]))
    # Re-parsing the edited frame must itself report a valid checksum.
    assert Frame.parse(out).checksum_ok is True


# --- Record-number encodings --------------------------------------------------------------


def test_preset_recnum_is_4_nibbles():
    # Preset 1 in the real dump (rec_num field bytes 7-10 == 00 00 00 01).
    raw = bytearray(_b(PRESET0_HEX))
    raw[7:11] = bytes([0x00, 0x00, 0x00, 0x01])
    payload = bytes(raw[13:273])
    raw[273:277] = checksum4(payload)
    f = Frame.parse(bytes(raw))
    assert f.rec_num == 1


def test_setlist_recnum_is_raw_byte():
    raw = bytearray(_b(SETLIST0_HEX))
    raw[7] = 19  # 20th setlist, 0-indexed
    payload = bytes(raw[10:84])
    raw[84:88] = checksum4(payload)
    f = Frame.parse(bytes(raw))
    assert f.rec_num == 19


# --- Error handling -------------------------------------------------------------------------


def test_unknown_type_byte_raises():
    raw = bytearray(_b(SETLIST0_HEX))
    raw[5] = 99
    with pytest.raises(FrameError):
        Frame.parse(bytes(raw))


def test_wrong_size_for_type_raises():
    raw = _b(SETLIST0_HEX) + b"\x00"  # corrupt length
    with pytest.raises(FrameError):
        Frame.parse(raw)


def test_corrupted_checksum_raises_in_strict_mode():
    raw = bytearray(_b(SETLIST0_HEX))
    raw[-2] ^= 0x0F  # flip the last checksum nibble
    with pytest.raises(ChecksumError):
        Frame.parse(bytes(raw), strict=True)


def test_corrupted_checksum_lenient_mode_flags_but_does_not_raise():
    raw = bytearray(_b(SETLIST0_HEX))
    raw[-2] ^= 0x0F
    f = Frame.parse(bytes(raw), strict=False)
    assert f.checksum_ok is False


@pytest.mark.parametrize("nudge", [1, -1, 5])
def test_checksum_property_random_corruption(nudge):
    raw = bytearray(_b(PRESET0_HEX))
    # Corrupt a single nibble byte inside the payload region (offsets 13..272).
    idx = 13 + (nudge % 200)
    raw[idx] = (raw[idx] + 1) & 0xF
    f = Frame.parse(bytes(raw), strict=False)
    assert f.checksum_ok is False


# --- Song 99-byte legacy variant -------------------------------------------------------------


def test_song99_variant_synthesized_and_round_trips():
    # No 99-byte Song exists in the corpus; synthesize one via our own encoder (matching
    # Song.SONG_SYSEX_LENGTH's legacy short form: 42 values instead of 76) and confirm it
    # parses with the song99 variant tag and round-trips byte-exact.
    values = list(range(42))
    f = Frame.new(2, rec_num=3, values=values)
    raw = f.to_bytes()
    assert len(raw) == 99
    parsed = Frame.parse(raw)
    assert parsed.variant == "song99"
    assert parsed.rec_num == 3
    assert parsed.values == values
    assert parsed.to_bytes() == raw


def test_song167_and_song99_both_accepted_by_layout():
    assert TYPE_LAYOUT[2].wire_sizes == (167, 99)


# --- Frame.new for fresh (non-parsed) records -----------------------------------------------


def test_frame_new_builds_valid_header_for_every_type():
    for type_, layout in TYPE_LAYOUT.items():
        nv = (layout.wire_sizes[0] - layout.data_off - 5) // 2
        f = Frame.new(type_, rec_num=0, values=[0] * nv)
        raw = f.to_bytes()
        assert len(raw) == layout.wire_sizes[0]
        reparsed = Frame.parse(raw)
        assert reparsed.type == type_
        assert reparsed.checksum_ok is True


def test_mutating_rec_num_after_parse_is_reflected_in_to_bytes():
    # Regression: to_bytes() must synthesize the header from Frame's own fields, not copy
    # raw's header bytes verbatim -- otherwise mutating .rec_num post-parse (as preset
    # reordering does) would silently have no effect on the emitted bytes.
    f = Frame.parse(_b(PRESET0_HEX))
    assert f.rec_num == 0
    f.rec_num = 17
    raw = f.to_bytes()
    assert len(raw) == len(_b(PRESET0_HEX))
    reparsed = Frame.parse(raw)
    assert reparsed.rec_num == 17
    assert reparsed.checksum_ok is True
    # Payload is untouched by the rec_num change.
    assert reparsed.values == f.values


def test_config_has_no_record_number():
    layout = TYPE_LAYOUT[4]
    nv = (layout.wire_sizes[0] - layout.data_off - 5) // 2
    f = Frame.new(4, rec_num=0, values=[0] * nv)
    raw = f.to_bytes()
    # No record-number field: bytes 7-8 are directly the 2-nibble LEN field (nv=255 -> 0x0F 0x0F).
    assert raw[7:9] == bytes([0x0F, 0x0F])
    reparsed = Frame.parse(raw)
    assert reparsed.rec_num == 0
