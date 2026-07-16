"""In-memory fake Transport for comms tests -- no real MIDI hardware needed. Scripts device
replies by inspecting the outgoing request bytes, so tests can build canned Frame replies
using our own encoder (lflegacy.codec.frame.Frame) rather than hand-written byte literals."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

ReplyFn = Callable[[bytes], "bytes | None"]


@dataclass
class FakeTransport:
    """`on_send(request_bytes) -> reply_bytes | None` decides what (if anything) the fake
    device sends back. `None` simulates silence (a timed-out read). Every sent frame is
    recorded in `sent`, in order, for assertions on golden bytes and call sequencing."""

    on_send: ReplyFn = field(default=lambda data: None)
    sent: list[bytes] = field(default_factory=list)
    _pending_reply: bytes = field(default=b"", repr=False)

    def send(self, data: bytes) -> None:
        self.sent.append(bytes(data))
        reply = self.on_send(bytes(data))
        self._pending_reply = bytes(reply) if reply else b""

    def read_frames(self, idle_timeout: float = 1.0, overall_timeout: float = 10.0) -> list[bytes]:
        return [self._pending_reply] if self._pending_reply else []

    def read_one_frame(self, overall_timeout: float = 3.0) -> bytes:
        reply, self._pending_reply = self._pending_reply, b""
        return reply

    def flush_input(self) -> None:
        self._pending_reply = b""

    def close(self) -> None:
        pass
