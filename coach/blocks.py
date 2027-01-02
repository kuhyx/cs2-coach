"""A long day of one drill: one session per map, never the same map loaded twice in a row for nothing.

kuhy, 2027-01-01: "if it wants me to do "n" minutes on map "m" and with drill "z" in total it should not artificially
split it" (Trade your mate, whose duels are all on Dust2, came as three blocks of it: out of the server and back in
for the same trades). So a day is cut only to change map: at most one block per map the drill still has that day
(maps(), history.played_maps). One map, or none left: all the minutes in one session. That is stronger than the cap
below. A Workshop course in his own CS2 (crosshair height) is one session too.

With maps to spare, blocks are of BLOCK_MIN at most (kuhy, 2026-12-29: every task in subtasks "NO LONGER than 15
minutes"); a drill's own "block" (drills.json) can only make them shorter. Each is logged on its own minutes;
coach.refill starts the next one, on a map not played that day (avoid()). The session carries [block n, of total] (the lock's
strip and the app show "block 1/2"). Rule DM has no map of ours: its blocks end with Valve's maps (coach.dmblock).
Peeks (EVEN) go over ALL their maps, the day split evenly (kuhy, 2027-01-02: "take ALL THE MAPS ... split the time
EVNELY among them"), each at least BLOCK_MIN; one ends early only when perfect (PeekReplay Park.cs).
A real match is never cut, nor is a drill with "whole": true (spray, kuhy, 2026-12-30: "no reason to split and
reload the server").
"""
from __future__ import annotations

import math
from datetime import date

from coach import history, leadin, matchnoshow, nadefocus, serverdrills
from coach import today as plan

EVEN = ("peeks",)  # the day split evenly over every map, BLOCK_MIN each at least
BLOCK_MIN = 15  # the most one session takes, with another map to go to


def maps(d: dict) -> list[str]:
    """The maps a long day of server drill `d` goes round: those with data, or only its focus map
    (coach.nadefocus: smokes). None: not a server drill."""
    sd = serverdrills.get(d["id"])
    if not sd:
        return []
    if focus := nadefocus.of(d):
        return [focus]
    return sd.maps((d.get("launch") or {}).get("maps") or [])


def _fresh(d: dict, day: str) -> tuple[list[str], list[str]]:
    """(maps() played on plan day `day`, those not yet)."""
    every, played = maps(d), history.played_maps(d["id"], day)
    return [m for m in every if m in played], [m for m in every if m not in played]


def avoid(d: dict, ahead: str | None, but: list[str] | None) -> list[str]:
    """The maps a session of `d` does not start on: `but` (coach.refill's) and those played that day,
    while another is left; a lead-in's next block (Trade) and a ▶ by hand come with no `but`."""
    but = but or []
    played, fresh = _fresh(d, ahead or date.today().isoformat())
    return sorted({*but, *played}) if set(fresh) - set(but) else but


def cut(d: dict, minutes: int, ahead: str | None) -> tuple[int, list[int] | None]:
    """(this session's minutes, [block n, of total] or None) for a session of drill `d` with the
    day's `minutes` left, on plan day `ahead` (None: today)."""
    if d["id"] == matchnoshow.MATCH or d.get("whole") or minutes <= 0:
        return minutes, None
    size = min(d.get("block") or BLOCK_MIN, BLOCK_MIN)
    left = math.ceil(minutes / size)  # blocks still to play, this one too
    day = date.fromisoformat(ahead) if ahead else date.today()
    if d["id"] == "dm":
        it = next((i for i in plan.today(day)["items"] if i["drill"] == d["id"]), None)
        full = it.get("full", minutes) if it else minutes + leadin.verified_min(d["id"], day.isoformat())
        total = max(left, math.ceil(full / size))
    else:
        played, fresh = _fresh(d, day.isoformat())
        if not fresh:  # no map to change to: nothing to cut for
            return minutes, None
        left = min(max(1, minutes // BLOCK_MIN) if d["id"] in EVEN else left, len(fresh))
        total = len(played) + left
    return math.ceil(minutes / left), [total - left + 1, total] if total > 1 else None
