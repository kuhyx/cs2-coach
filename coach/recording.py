"""Every practice session on record, to watch back: a screen video and a CS2 demo.

Video: scripts/record_match.sh through cs2-coach-video.service (coach.video), the CS2
monitor into <XDG videos>/cs2/<time>_<drill>.mkv, from the session's start to its end.
Demo (server drills): GOTV on our drill server (coach.peekserver runs it with tv_enable 1)
records the session: the drill plugin (DrillCore Drill.Record) runs `tv_record
cs2coach_<plugin>_<time>` with the session's settings and `tv_stoprecord` when the drill
finishes or the coach stops the server (stop.json, peekserver.stop). collect() then moves
finished demos from the server's csgo folder to demos/drills/, where `playdemo` (or the
coach's demo tools) opens them. His own CS2 keeps no demo: CS2 on Linux opens no netcon,
so a client `record` never ran (2026-12-15). A match's demo is Valve's.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from coach import paths, serverdrills, video

DRILL_DEMOS = paths.DEMOS / "drills"
SETTLE_S = 20.0     # a demo unchanged this long is written out


def _csgo() -> Path | None:
    """The drill server's csgo folder, where GOTV writes."""
    d = serverdrills.server_root() / "game" / "csgo"
    return d if d.is_dir() else None


def start() -> None:
    """The video of the session that was just saved as active (the script names it after it)."""
    video.start()


def follow(a: dict) -> bool:
    """A server drill's video starts with his first rep (the plugin's clock.json), not at the
    launch: a video started then held only CS2's menu and quit dialog (pick 1797509079-6).
    Sets a["video"]; True when it started it now."""
    if not a.get("server") or a.get("video") or not serverdrills.started(a["drill"], a["server"]):
        return False
    video.start()
    a["video"] = time.time()
    return True


def stop() -> None:
    """The session ended: video off (the server's stop ends its demo)."""
    video.stop()


def collect(server_up: bool = False, now: float | None = None) -> list[Path]:
    """Move finished cs2coach_*.dem from the server's csgo folder to demos/drills/. None while
    the server runs (GOTV may still write one), nor one written to in the last SETTLE_S."""
    csgo = _csgo()
    if csgo is None or server_up:
        return []
    now = now or time.time()
    moved = []
    for f in sorted(csgo.glob("cs2coach_*.dem")):
        if now - f.stat().st_mtime < SETTLE_S:
            continue  # still being written
        DRILL_DEMOS.mkdir(parents=True, exist_ok=True)
        moved.append(Path(shutil.move(str(f), DRILL_DEMOS / f.name)))
    return moved
