"""Comms exception taxonomy."""
from __future__ import annotations


class CommsError(Exception):
    """Base class for all device-communication errors."""


class NoReply(CommsError):
    """The device didn't answer a request within its timeout budget."""


class FirmwareTooOld(CommsError):
    """The connected device's firmware doesn't support the requested operation."""
