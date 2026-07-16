from ..codec.frame import Frame
from .base import Record
from .config import Config
from .iaswitch import IASwitch
from .preset import Preset
from .setlist import Setlist
from .song import Song
from .sysexmsg import SysexMsg

_REGISTRY: dict[int, type[Record]] = {
    Preset.TYPE: Preset,
    Song.TYPE: Song,
    IASwitch.TYPE: IASwitch,
    Config.TYPE: Config,
    Setlist.TYPE: Setlist,
    SysexMsg.TYPE: SysexMsg,
}


def wrap(frame: Frame) -> Record:
    """Return the typed model view for a Frame, dispatching on frame.type."""
    cls = _REGISTRY.get(frame.type)
    if cls is None:
        raise ValueError(f"no model registered for frame type {frame.type}")
    return cls(frame)


__all__ = ["wrap", "Record", "Preset", "Song", "IASwitch", "Config", "Setlist", "SysexMsg"]
