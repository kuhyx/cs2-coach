"""Rule DM's block between maps (review 1797531901: all 4 maps had ended by t=2590 s, a video was
playing at 2671 s and the desktop showing at 2926 s, so 30 of his 90 minutes were lost after a
normal map end; the queue and its nudge, coach.dmqueue and dmhint.QUEUE, only covered the first
queue).

While a DM session that has seen DM is short of its minutes (ok_time false: his active minutes,
the one count of minutes everywhere, not the on-map ones):

  between maps    GSI left the mode for CS2's menu (dmdrill.judge's "menu") and stayed there LOAD_S:
                  the coach queues again (coach.dmqueue, no disconnect: he is in the menu) and the strip
                  says how the queue stands, alone (the block's line(), "Map 5/9 · 44/72 min",
                  goes to his console, coach.dmconsole); still
                  not searching NUDGE_S after the map's end: "Queue now" (coach.dmhint), and a
                  desktop notification at 30 s and at 90 s.
  CS2 not in front   for AWAY_S (60 s): a desktop notification with the same line, once each
                  time he is away.
  no DM for IDLE_S (20 min after his last DM): close() ends it as "partial" (its minutes pay the
                  lock, coach.session_end.finish), or "dropped" with nothing to credit. Before
                  that only his own Finish in the app ends it short.

Its state: data/dmblock.json, for one session (keyed by its start).
"""
from __future__ import annotations

import fcntl
import json
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager

from coach import cs2ctl, dmqueue
from coach.dmmaps import PLAYED_S
from coach.paths import ROOT

STATE = ROOT / "data" / "dmblock.json"
LOAD_S = 20          # s in the menu before the coach clicks: Valve's DM server moves him to the next map by
                     # itself, and GSI says "menu" while it loads (2026-12-30: 4 s, about 10 s on a busy PC);
                     # the coach took that for the menu and moved his mouse and clicked as the map came up
NUDGE_S = (30, 90)   # s after the map's end, not searching: "Queue now"
AWAY_S = 60          # s with CS2 not the window in front: the notification
IDLE_S = 20 * 60     # s with no DM: the block ends as partial


def short(a: dict, ev: dict) -> bool:
    """A DM block running, short of its minutes, DM seen."""
    return a.get("drill") == "dm" and a.get("stage") != "score" and bool(ev.get("seen_map")) and not ev.get("ok_time")


def line(ev: dict) -> str:
    """'Map 5/9 · 44/72 min': the map he plays next (on a map: this one) of the block's, and his minutes."""
    r = ev.get("rules") or {}
    maps, w = r.get("maps") or [], r.get("weekly")
    done = w["played"] if w else sum(m.get("min", 0) * 60 >= PLAYED_S for m in maps)
    now_on = bool(ev.get("on_map")) and bool(maps) and maps[-1].get("min", 0) * 60 >= PLAYED_S
    of = f"/{w['of']}" if w else ""
    return f"Map {done + 1 - now_on}{of} · {ev.get('active_min', 0):g}/{ev.get('need_min', 0):g} min"


@contextmanager
def _held(a: dict) -> Iterator[dict]:
    """The session's state, read and written under a lock: the app and the lock poll at once."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with STATE.with_suffix(".lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            s = json.loads(STATE.read_text())
        except (OSError, json.JSONDecodeError):
            s = {}
        if s.get("started") != a["started"]:
            s = {"started": a["started"]}
        yield s
        STATE.write_text(json.dumps(s))


def watch(a: dict, ev: dict, now: float) -> tuple[float, str | None, str] | None:
    """Each live poll (coach.dmhint.hint): the focus nudge, and between maps the queue. Between
    maps (seconds since the map's end, the queue's state, line()), else None."""
    if not short(a, ev):
        return None
    say = line(ev)
    with _held(a) as s:
        _away(s, now, say)
        if ev.get("on_map") or not ev.get("menu") or not ev.get("cs2"):
            s.pop("gap", None)  # not the menu: the next menu waits LOAD_S from its own start
            return None
        gap = (ev.get("wins") or [[0, 0]])[-1][1]  # the map's end: one queue per gap
        if s.get("gap") != gap:
            s.update(gap=gap, t0=now, told=[], queued=None)
        waited = now - s["t0"]
        if s.get("queued") is None:
            if waited < LOAD_S:
                return waited, "loading", say
            s["queued"] = now
            dmqueue.start(now, disconnect=False)
        st = dmqueue.state(s["queued"])
        if st != "queued" and (due := [n for n in NUDGE_S if waited >= n and n not in s["told"]]):
            s["told"] += due
            _send("Queue now: PLAY > Deathmatch", say)
        return waited, st, say


def _away(s: dict, now: float, say: str) -> None:
    if front():
        s["away"] = None
        return
    s["away"] = s.get("away") or now
    if now - s["away"] >= AWAY_S and s.get("away_told") != s["away"]:
        s["away_told"] = s["away"]
        _send("Back to CS2: your DM block is on", say)


def front() -> bool:
    """CS2's window is the one in front (unknown: True, no nudge)."""
    try:
        act = subprocess.run(["xdotool", "getactivewindow"], capture_output=True, text=True, timeout=5,
                             check=False).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return True
    return bool(act) and act == cs2ctl.cs2_window()


def close(a: dict, ev: dict, now: float | None = None) -> bool:
    """Each tick (coach.practice): no DM for IDLE_S while short, so the block ends. True: ended."""
    wins = ev.get("wins") or []
    if not short(a, ev) or ev.get("on_map") or not wins or (now or time.time()) - wins[-1][1] < IDLE_S:
        return False
    from coach import practice as P
    from coach.launch import PracticeError
    try:
        P.finish()  # short: "partial", its minutes paid the lock
    except PracticeError:
        P._save_active(None, "dropped")  # nothing to credit
    return True


def _send(head: str, body: str) -> None:
    try:
        subprocess.run(["notify-send", "-a", "cs2-coach", "-u", "critical", "-i", "applications-games", head, body],
                       timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass
