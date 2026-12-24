"""Was the key recorder running while he was on the map? (idea 1798138088-1: a match with 0 shots, and no
telling "nobody played" from "nothing was recorded"; a recorder down in a real match costs its live minutes.)

evidence(): "recorder" for the time on the map, from coach.heartbeat's spans:
  "down"    no beat for over 30 s of it, at any point, not only at the end
  "ok"      it ran and keys, clicks or mouse moves came
  "silent"  it ran and nothing came: no input reached this PC (he may still play over Remote Play)
no key at all: not known (no time on the map yet). Map time before the first beat ever is "down" only without input.
warn(): down now, in a match: one notification and one restart of its unit a session.
why(): the session review's note for first shots that are not there.
"""
from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from itertools import pairwise
from pathlib import Path

from coach import heartbeat, pluginready, video

UNIT = "cs2-coach-inputrec.service"
OFF = "Key recorder is off: this match won't count"
BOOT = time.time()  # with no beat ever: down counts from when this coach started looking


def logs_since(folder: Path, since: float) -> list[Path]:
    """The input logs in `folder` written to since `since`, oldest first."""
    return sorted(p for p in folder.glob("*.csv.gz") if p.stat().st_mtime >= since) if folder.exists() else []


def on_map(wins: Iterable, lo: float, hi: float) -> float:
    """Seconds of the map windows `wins` inside [lo, hi]."""
    return sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in wins)


def state(up: list[list[float]], wins: list, minutes: set[int]) -> str | None:
    """`up`: the recorder's spans; `minutes`: the unix minutes with input on the map."""
    first = up[0][0] if up else math.inf
    gaps = [(p[1], q[0]) for p, q in pairwise(up)] + [(s[1], math.inf) for s in up[-1:]]
    if not any(m * 60 < first for m in minutes):  # else a recorder from before the heartbeat wrote them
        gaps.append((-math.inf, first))
    if any(on_map(wins, lo, hi) > heartbeat.DOWN_S for lo, hi in gaps):
        return "down"
    if minutes:
        return "ok"
    return "silent" if any(lo <= b and a <= hi for lo, hi in up for a, b in wins) else None


def evidence(logs: list[Path], wins: list, minutes: set[int]) -> dict:
    s = state(heartbeat.spans(), wins, minutes)
    return {"inputs": bool(logs)} | ({"recorder": s} if s else {})


def warn(a: dict, ev: dict, save: Callable[[dict], None]) -> bool:
    """In a match on its map with the recorder down now (not a gap it came back from). True if sent."""
    if a.get("drill") != "match" or a.get("recorder_t") or not all(ev.get(k) for k in ("on_map", "gsi", "cs2")):
        return False
    up, now = heartbeat.spans(), time.time()
    if on_map(ev["wins"], up[-1][1] if up else BOOT, now) <= heartbeat.DOWN_S:
        return False
    a["recorder_t"] = now
    save(a)
    _restart()
    pluginready._send(OFF, "Restarting it now: once it runs, your minutes count again.")
    return True


def _restart() -> None:
    video.systemctl("restart", UNIT)


def why(rec: dict) -> str | None:
    """Why the session has no first shots, as far as the recorder can tell."""
    ev = rec.get("evidence") or {}
    if ev.get("recorder") == "down":
        return "key recorder down"
    return "no clicks" if ev.get("recorder") and not ev.get("shots") else None
