"""Every practice session on record, to watch back: a screen video and a CS2 demo.

Video: scripts/record_match.sh through cs2-coach-video.service (coach.video), the CS2
monitor into <XDG videos>/cs2/<time>_<drill>.mkv, from the session's start to its end (a server
drill's from its first rep, a ▶ match's from its map: coach.matchvideo).
Demo (server drills): GOTV on our drill server (coach.peekserver runs it with tv_enable 1)
records the session: the drill plugin (DrillCore Drill.Record) runs `tv_record
cs2coach_<plugin>_<time>` with the session's settings and `tv_stoprecord` when the drill
finishes or the coach stops the server (stop.json, peekserver.stop). collect() then moves
finished demos from the server's csgo folder to demos/drills/ as cs2coach_<drill>_<time>, where `playdemo` (or the
coach's demo tools) opens them. A session with no rep row and no shot keeps no demo (kept():
review 1797519256, a 102 s demo of a map he never reached). His own CS2 opens no netcon on Linux, so a
client `record` never ran (2026-12-15); since review 1797584299 Rule DM records each map in his CS2 through
the bound key (coach.dmdemo, read by coach.dmdemoread). A match's demo is Valve's.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from coach import dmdemo, matchvideo, paths, serverdrills, video

DRILL_DEMOS = paths.DEMOS / "drills"
SETTLE_S = 20.0     # a demo unchanged this long is written out


def _csgo() -> Path | None:
    """The drill server's csgo folder, where GOTV writes."""
    d = serverdrills.server_root() / "game" / "csgo"
    return d if d.is_dir() else None


def start(a: dict | None = None) -> None:
    """The video of the session `a` that was just saved as active (the script names it after it);
    a ▶ match's waits for its map (follow)."""
    if a is None or not matchvideo.waits(a):
        video.start()


def follow(a: dict, ev: dict | None = None) -> bool:
    """A server drill's video starts with his first rep (the plugin's clock.json), not at the
    launch: a video started then held only CS2's menu and quit dialog (pick 1797509079-6); a ▶
    match's on the first tick whose evidence `ev` saw its map (coach.matchvideo).
    Sets a["video"]; True when it started it now."""
    if matchvideo.waits(a):
        return matchvideo.follow(a, ev or {})
    if not a.get("server") or a.get("video") or not serverdrills.started(a["drill"], a["server"]):
        return False
    video.start()
    a["video"] = time.time()
    return True


def stop() -> None:
    """The session ended: video off (the server's stop ends its demo), and a DM map's demo (coach.dmdemo)."""
    video.stop()
    dmdemo.stop()


def collect(server_up: bool = False, now: float | None = None) -> list[Path]:
    """Move finished cs2coach_*.dem from the server's csgo folder to demos/drills/, named after the
    drill (cs2coach_peeks_<time>, coach.drilldemo: the plugin's name let another drill's demo in). None while
    the server runs (GOTV may still write one), nor one written to in the last SETTLE_S."""
    from coach import drilldemo  # it reads demos/drills/ through this module
    csgo = _csgo()
    if csgo is None or server_up:
        return []
    now = now or time.time()
    moved = []
    for f in sorted(csgo.glob("cs2coach_*.dem")):
        if now - f.stat().st_mtime < SETTLE_S:
            continue  # still being written
        DRILL_DEMOS.mkdir(parents=True, exist_ok=True)
        moved.append(Path(shutil.move(str(f), DRILL_DEMOS / drilldemo.renamed(f.name))))
    return moved


def kept(rec: dict, demo: Path) -> Path | None:
    """The session's demo, or None once deleted: a session with no rep row and no shot
    (pick 1797519256-2: its numbers are all null, noise for the review), or one that moved
    to its offline version (coach.offline: his shots are offline, the server's demo saw none)."""
    ev = rec.get("evidence") or {}
    if rec.get("rows") or (ev.get("shots") and not ev.get("offline_t")):  # offline: the server's, menu only
        return demo
    demo.unlink(missing_ok=True)
    return None


def readable(demo: Path) -> bool:
    """demoparser2 gets through the demo's entities (the spray drill's beams once made every
    read fail with EntityNotFound: coach.sessionreview could not use the demo)."""
    from demoparser2 import DemoParser
    try:
        DemoParser(str(demo)).parse_event("weapon_fire")
    except KeyboardInterrupt:
        raise
    except BaseException:  # noqa: BLE001  (its own untyped errors; a Rust panic is a BaseException)
        return False
    return True


ROUND_S = 3600      # DrillCore Drill.HoldClock: the round clock a session plays under (60 min)
ROUND_TIME = "CCSGameRulesProxy.CCSGameRules.m_iRoundTime"


def one_round(demo: Path) -> bool:
    """The session was one round under a 60 min clock: no round ended, the freeze time never
    came back once it was over (a new round's would hold him still), and the round clock had
    ROUND_S at the last event (review 1797511349: the game mode's 1:55, then 0:00 for the rest).
    The game rules come with the demo's events: parse_ticks has rows for real players only,
    and a self-test has bots."""
    import pandas as pd
    from demoparser2 import DemoParser
    cols = ["tick", "is_freeze_period", ROUND_TIME]
    try:
        p = DemoParser(str(demo))
        names = p.list_game_events()
        if "round_end" in names:
            return False
        evs = p.parse_events([n for n in names if n != "server_cvar"], other=["is_freeze_period", ROUND_TIME])
        t = pd.concat([df[cols] for _, df in evs if set(cols) <= set(df.columns)]).dropna().sort_values("tick")
    except KeyboardInterrupt:
        raise
    except BaseException:  # noqa: BLE001  (as in readable)
        return False
    frozen = t["is_freeze_period"].astype(bool).tolist()
    live = frozen.index(False) if False in frozen else len(frozen)
    return live < len(frozen) and not any(frozen[live:]) and int(t[ROUND_TIME].iloc[-1]) >= ROUND_S
