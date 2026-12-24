"""High-level, Qt-independent device session: wraps a Transport + Timing with the
whole-dump and per-record operations the UI needs. Kept separate from any Qt threading so
it's directly unit-testable against FakeTransport (see tests/fake_transport.py)."""
from __future__ import annotations

from ..codec.dump import Dump
from ..codec.frame import TYPE_NAMES, Frame
from ..comms import protocol as P
from ..comms.transport import Transport
from ..model.config import MODEL_JR, MODEL_PRO
from ..model.constants import RECORD_COUNTS, DeviceProfile, profile_for_model_flag

# Save/pull order for a full dump: Preset, Song, Setlist, IASwitch, SysexMsg, Config --
# matches the original editor's SaveSysexFile order (see docs/LEGACY_PROTOCOL.md).
FULL_DUMP_TYPES: tuple[int, ...] = (1, 2, 5, 3, 6, 4)

ProgressCB = "callable | None"  # (done, total, label) -> None


class DeviceSession:
    def __init__(self, transport: Transport, *, dev_id: int = 0x7F, timing: P.Timing | None = None):
        self.transport = transport
        self.dev_id = dev_id
        self.timing = timing or P.Timing()
        self.info: P.DeviceInfo | None = None
        self.missing: list[tuple[int, int]] = []  # (type, rec_num) the last bulk read skipped

    def connect(self) -> P.DeviceInfo:
        self.info = P.connection_test(self.transport, dev_id=self.dev_id, timing=self.timing)
        return self.info

    @property
    def profile(self) -> DeviceProfile | None:
        if self.info is None:
            return None
        return profile_for_model_flag(MODEL_JR if self.info.is_jr else MODEL_PRO)

    def close(self) -> None:
        self.transport.close()

    # --- per-record ------------------------------------------------------------------------

    def pull_record(self, type_: int, rec_num: int) -> Frame:
        op = P.OP_FOR_TYPE[type_]
        return P.pull_record(self.transport, op, rec_num, dev_id=self.dev_id, timing=self.timing)

    def push_record(self, frame: Frame) -> None:
        P.send_record(self.transport, frame, timing=self.timing)

    def read_back_compare(self, frame: Frame) -> bool:
        """Pull the same (type, rec_num) back and compare decoded values. Writes are
        fire-and-forget (see docs/LEGACY_PROTOCOL.md) -- this is the only honest way to
        confirm one actually landed."""
        remote = self.pull_record(frame.type, frame.rec_num)
        return remote.values == frame.values

    # --- bulk ------------------------------------------------------------------------------

    def pull_type(
        self, type_: int, rec_nums: list[int], *, progress_cb=None, cancel_event=None
    ) -> list[Frame]:
        self.missing = []
        return self._pull(type_, rec_nums, progress_cb, cancel_event)

    def _pull(self, type_, rec_nums, progress_cb, cancel_event) -> list[Frame]:
        skipped: list[int] = []
        frames = P.pull_records(
            self.transport, P.OP_FOR_TYPE[type_], rec_nums, dev_id=self.dev_id, timing=self.timing,
            progress_cb=progress_cb, cancel_event=cancel_event, missing=skipped,
        )
        self.missing += [(type_, n) for n in skipped]
        return frames

    def push_frames(self, frames: list[Frame], *, progress_cb=None, cancel_event=None) -> None:
        P.send_records(
            self.transport, frames, timing=self.timing, progress_cb=progress_cb,
            cancel_event=cancel_event,
        )

    def pull_full_dump(self, *, progress_cb=None, cancel_event=None) -> Dump:
        """Requires firmware >= 1.30 (MidiFootController.java NEEDED_FIRMWARE_MIN) -- the
        same per-record request mechanism used for a single record, swept over every slot
        of every type. Records skipped along the way are listed in `self.missing`; a unit that
        stops answering, or a cancel, raises instead of returning part of a rig."""
        self.missing = []
        if self.info is None:
            self.connect()
        P.require_partial_dump_support(self.info)

        total = sum(RECORD_COUNTS[t] for t in FULL_DUMP_TYPES)
        done_so_far = 0
        all_frames: list[Frame] = []
        for type_ in FULL_DUMP_TYPES:
            count = RECORD_COUNTS[type_]

            def relay(done, _total, rec_num, base=done_so_far, t=type_):
                if progress_cb is not None:
                    progress_cb(base + done, total, f"{TYPE_NAMES[t]} {rec_num + 1}")

            frames = self._pull(type_, list(range(count)), relay, cancel_event)
            all_frames.extend(frames)
            done_so_far += count
        return Dump(frames=all_frames)

    def push_full_dump(self, dump: Dump, *, progress_cb=None, cancel_event=None) -> None:
        order = {t: i for i, t in enumerate(FULL_DUMP_TYPES)}
        frames = sorted(
            (f for f in dump.frames if isinstance(f, Frame)),
            key=lambda f: (order.get(f.type, len(FULL_DUMP_TYPES)), f.rec_num),
        )
        self.push_frames(frames, progress_cb=progress_cb, cancel_event=cancel_event)

    def select_preset(self, preset_num: int, midi_channel: int) -> None:
        P.select_preset(self.transport, preset_num, midi_channel, timing=self.timing)
