"""His CS2 userdata settings, put back after the clip CS2 (coach.roundclips) touched them."""
from __future__ import annotations

from pathlib import Path

from coach import cs2procs
from coach.paths import steam_root, steamid64

ACCOUNT = 76561197960265728  # steamid64 - this = the userdata folder


def snapshot() -> dict[Path, bytes]:
    """His CS2 userdata settings (local/cfg and remote), to put back whatever our CS2 touched."""
    sid, root = steamid64(), steam_root()
    if not (sid and root):
        return {}
    base = root / "userdata" / str(int(sid) - ACCOUNT) / "730"
    return {f: f.read_bytes() for d in (base / "local" / "cfg", base / "remote") if d.is_dir()
            for f in d.iterdir() if f.is_file()}


def restore(snap: dict[Path, bytes]) -> None:
    if cs2procs.his():  # his game owns them now
        return
    for f, b in snap.items():
        if not f.is_file() or f.read_bytes() != b:
            f.write_bytes(b)
