"""Every practice session on record, to watch back: a screen video and a CS2 demo.

Video: scripts/record_match.sh through cs2-coach-video.service (coach.video), the CS2
monitor into ~/Videos/cs2/<time>_<drill>.mkv, from the session's start to its end.
Demo (drills, not matches: Valve's demo of a match comes anyway): once he is on the drill
map, CS2 records his own view (client `record` over netcon) into csgo/cs2coach_<drill>_<time>.dem;
the session's end stops it and collect() moves finished demos to demos/drills/, where
`playdemo` (or the coach's demo tools) can open them.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from coach import cs2ctl, paths, video

DRILL_DEMOS = paths.DEMOS / "drills"
SETTLE_S = 20.0     # a demo unchanged this long after the session is written out


def _send(cmds: list[str]) -> bool:
    return cs2ctl.netcon(cmds)


def _csgo() -> Path | None:
    cs2 = paths.cs2_dir()
    return cs2 / "game" / "csgo" if cs2 else None


def start() -> None:
    """The video of the session that was just saved as active (the script names it after it)."""
    video.start()


def on_map(a: dict, ev: dict) -> bool:
    """Start his demo once he is on the drill map. True if `a` changed (save it)."""
    if a.get("demo") or a["drill"] == "match" or not ev.get("on_map"):
        return False
    name = f"cs2coach_{a['drill']}_{time.strftime('%Y%m%d_%H%M%S')}"
    if not _send([f"record {name}"]):
        return False
    a["demo"] = name
    return True


def stop(a: dict | None) -> None:
    """The session ended: video off, demo stopped."""
    video.stop()
    if a and a.get("demo"):
        _send(["stop"])


def collect(recording: str | None = None, now: float | None = None) -> list[Path]:
    """Move finished cs2coach_*.dem from CS2's csgo folder to demos/drills/; never the one
    still `recording`, nor one written to in the last SETTLE_S."""
    csgo = _csgo()
    if csgo is None:
        return []
    now = now or time.time()
    moved = []
    for f in sorted(csgo.glob("cs2coach_*.dem")):
        if f.stem == recording or now - f.stat().st_mtime < SETTLE_S:
            continue  # still being written
        DRILL_DEMOS.mkdir(parents=True, exist_ok=True)
        moved.append(Path(shutil.move(str(f), DRILL_DEMOS / f.name)))
    return moved
