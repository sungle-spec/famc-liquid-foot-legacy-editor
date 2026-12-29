"""
.syx file I/O for the legacy Liquid Foot Pro/Junior format: split a byte stream into
individual frames, parse each by its declared type, and preserve anything unrecognized
verbatim. See docs/LEGACY_PROTOCOL.md.

A backup file is a flat concatenation of frames -- no wrapper, no index -- in the order
preset, song, setlist, IASwitch, sysexmsg, config (the original editor's `SaveSysexFile`
order). This module never reorders records: `Dump.save` writes frames back in the order
they were loaded (or appended), so a load/save round-trip is byte-exact.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from .frame import Frame, FrameError, split_frames

# Canonical save order, matching the original editor. Only used by `sort_for_save`; loading
# and saving otherwise preserve whatever order the frames arrive in.
SAVE_ORDER: tuple[int, ...] = (1, 2, 5, 3, 6, 4)  # Preset, Song, Setlist, IASwitch, SysexMsg, Config


@dataclass
class UnknownFrame:
    """A raw F0..F7 message that didn't parse as any known record type. Preserved
    byte-for-byte so a load/save round-trip never silently drops data."""

    raw: bytes

    def to_bytes(self) -> bytes:
        return self.raw


@dataclass
class Dump:
    """An ordered collection of frames loaded from (or destined for) a .syx file."""

    frames: list  # list[Frame | UnknownFrame], in file order

    @classmethod
    def from_bytes(cls, data: bytes, *, strict: bool = False) -> "Dump":
        frames: list = []
        for raw in split_frames(data):
            try:
                frames.append(Frame.parse(raw, strict=strict))
            except FrameError:
                frames.append(UnknownFrame(raw=raw))
        return cls(frames=frames)

    @classmethod
    def load(cls, path: str | os.PathLike, *, strict: bool = False) -> "Dump":
        with open(path, "rb") as fh:
            return cls.from_bytes(fh.read(), strict=strict)

    def to_bytes(self) -> bytes:
        return b"".join(f.to_bytes() for f in self.frames)

    def save(self, path: str | os.PathLike) -> None:
        """Write the dump atomically so a crash mid-save cannot leave a truncated .syx."""
        path = os.fspath(path)
        tmp = f"{path}.tmp"
        try:
            with open(tmp, "wb") as fh:
                fh.write(self.to_bytes())
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def by_type(self, type_: int) -> list[Frame]:
        return [f for f in self.frames if isinstance(f, Frame) and f.type == type_]

    def get(self, type_: int, rec_num: int) -> Frame | None:
        for f in self.frames:
            if isinstance(f, Frame) and f.type == type_ and f.rec_num == rec_num:
                return f
        return None

    def put(self, new_frame: Frame) -> None:
        """Replace the record matching (type, rec_num) in place, or append if new."""
        for i, f in enumerate(self.frames):
            if isinstance(f, Frame) and f.type == new_frame.type and f.rec_num == new_frame.rec_num:
                self.frames[i] = new_frame
                return
        self.frames.append(new_frame)

    def counts(self) -> dict[int, int]:
        out: dict[int, int] = {}
        for f in self.frames:
            if isinstance(f, Frame):
                out[f.type] = out.get(f.type, 0) + 1
        return out
