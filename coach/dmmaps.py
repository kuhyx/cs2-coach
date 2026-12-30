"""Rule deathmatch: every Valve DM map scored on its own (review 1797531901: 4 complete maps of
about 629 s each were reported as one 41.7-minute session with a single 30.5 % moving figure, so a
map he got sloppier in, or one that kept the rule, was hidden in the average).

coach.dmdrill.judge keeps rules["maps"], one entry per map in time order:

  start, end    unix seconds, its first window's start and its last one's end
  min           live minutes on it (no warmup, no end-of-map vote: session_math.on_live)
  kills, counted, hs   as the session's, over this map's kills only
  first_shots, moving_pct, counter_of_moving_stops_pct, release_pct   over its first shots
  kept          every judged check of the rule kept on this map. None, neither a pass nor a miss:
                nothing judged, no kill (coach.dmnokill), or no check broke but the tap rule's
                moving share was too thin to judge (coach.dmrule.moving; review 1798639088: a map
                of 39 first shots, 23.1 % moving over the 15 % limit, read as kept)

A map is the session's on-map windows (session_math.windows) between two map changes: a window
starts a new map when GSI showed the end-of-map vote or a warmup since the last one, another map
name, or his kills counter went back (a new map or server). A short GSI gap inside a map (1-7 s
in his sessions) keeps the map whole.

The weekly block (drills.json dm "weekly", Sunday 90 minutes): rules["weekly"] = {"of": its
maps (90 / 10 = 9), "played": blocks(), the live minutes of this session's maps and the earlier
ones for the same plan day, by 10, rounded down, "judged": those maps with a kept verdict, "kept":
the ones that kept the rule}, so a block he stops at 43 minutes still records its 4 maps. Minutes,
not maps of 9 live ones (review 1798639088: he joined a map with 8:52 left on its clock, so playing
it to the end counted as nothing, and after 12.3 more live minutes the block still said 4). "kept"
is over every judged map, however short, so it can be more than "played". report() reads
"maps kept 1/4: 31/28/33/30 % moving; weekly: 4 of 9 maps played, 1 of 4 judged maps kept".

"halves" (review 1798638284: a map read 34.5 % counter-strafed, about 52 % at its start and 19 %
later; review 1798640852 put the same split down to 3 minutes and added the kills): the map's first
and second half of played time (its windows, time out of CS2 already cut), the cut never later than
HALF_S, so on a map past 10 minutes it stays put while it goes on. Each: first shots, moving and
counter-strafed %, and coach.dmlives' seconds, kills, deaths, headshot % and median life. A map
under HALVES_S has none. coach.dmstep wants the rest of a map past HALF_S under the target too.

keep() also moves each map's lives (coach.dmlives) into rules["lives"].
"""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from datetime import date

from coach import dmbursts, dmlives, dmnokill, drillplan, history, today
from coach.dmopen import gun_kills
from coach.dmrule import MOVING_CHECK
from coach.paths import ROOT

DRILLS = ROOT / "drills" / "drills.json"
MAP_S = 600                  # a Valve DM map: 10 minutes
JUDGE_S = 60                 # shorter (a few s cut off by a vote or warmup): no map of "maps kept"
HALF_S = MAP_S / 2           # a map's "first half" ends here at the latest: 5 minutes played
HALVES_S = 180               # s played: a shorter map has no halves
HALF_KEYS = ("first_shots", "moving_pct", "counter_of_moving_stops_pct")
NEW_MAP = ("gameover", "warmup")
Win = tuple[float, float]


def split(samples: list[dict], wins: list[Win]) -> list[list[Win]]:
    """The windows grouped by map (the module doc)."""
    out: list[list[Win]] = []
    for w in wins:
        if out and not _new(samples, out[-1], w):
            out[-1].append(w)
        else:
            out.append([w])
    return out


def _new(samples: list[dict], before: list[Win], w: Win) -> bool:
    lo, end = before[0][0], before[-1][1]
    gap = [s for s in samples if end <= s["t"] < w[0]]
    if any(s.get("phase") in NEW_MAP for s in gap):
        return True
    old = [s for s in samples if lo <= s["t"] <= end and s.get("map")]  # a post in the menu has none
    new = [s for s in samples if w[0] <= s["t"] <= w[1] and s.get("map")]
    if old and new and old[-1].get("map") != new[0].get("map"):
        return True
    k_old, k_new = _kills(reversed(old)), _kills(new)
    return k_old is not None and k_new is not None and k_new < k_old


def _kills(ss) -> int | None:
    return next((s["kills"] for s in ss if s.get("me") and isinstance(s.get("kills"), int)), None)


def first(shots: list[tuple[float, str]]) -> dict:
    """analyze_log_window's shares over these first shots (time, class)."""
    c, n = Counter(k for _, k in shots), len(shots)
    moved = c["counter"] + c["release"] + c["moving"]

    def pct(part: int, whole: int) -> float | None:
        return round(100 * part / whole, 1) if whole else None
    return {"first_shots": n, "moving_pct": pct(c["moving"], n), "release_pct": pct(c["release"], n),
            "counter_of_moving_stops_pct": pct(c["counter"], moved)}


def halves(shots: list[tuple[float, str]], walked: dmlives.Walk) -> list[dict] | None:
    """One map's "halves" (the module doc), None: under HALVES_S of play."""
    wins = walked.wins
    total = sum(hi - lo for lo, hi in wins)
    if total < HALVES_S:
        return None
    left = min(HALF_S, total / 2)
    for lo, hi in wins:
        if hi - lo >= left:
            break
        left -= hi - lo
    cut = lo + left
    out = []
    for start, end in ((wins[0][0], cut), (cut, float("inf"))):  # a kill in the last post counts
        f = first([x for x in shots if start <= x[0] < end])
        out.append({k: f[k] for k in HALF_KEYS} | dmlives.numbers(walked, start, end))
    return out


Judge = Callable[[dict, dict, dict, Win], tuple[list[dict], int, int]]


def score(a: dict, samples: list[dict], shots: list[tuple[float, str]], clicks: list[tuple[float, str, str]],
          wins: list[Win], judge: Judge, local: bool, dead: list[Win]) -> list[dict]:
    """rules["maps"]; `judge(by gun, first shots, burst counts, (start, end))` gives a map's (checks, kills, counted)."""
    out = []
    for mw in split(samples, wins):
        lo, hi = mw[0][0], mw[-1][1]
        ms = [x for x in shots if lo <= x[0] <= hi]
        mc = [x for x in clicks if lo <= x[0] <= hi]
        by = gun_kills(a, [s for s in samples if lo <= s["t"] <= hi], ms, mc)
        f = first(ms)
        checks, kills, counted = judge(by, f, dmbursts.count(mc, samples, mw, dead), (lo, hi))
        judged = [c["ok"] for c in checks if c["ok"] is not None]
        kept = all(judged) if judged and kills else None  # no kill: coach.dmnokill
        if kept and any(c["what"] == MOVING_CHECK and c["ok"] is None for c in checks):
            kept = None  # the rule's main point went unjudged: no pass
        out.append({"start": round(lo), "end": round(hi), "min": round(sum(b - x for x, b in mw) / 60, 1),
                    "kills": kills, "counted": counted, "hs": sum(c[1] for c in by.values()), **f,
                    "kept": False if local else kept})
        walked = dmlives.walk(a, samples, dead, mw)
        out[-1]["lives"] = dmlives.entries(walked, ms)
        if h := halves(ms, walked):
            out[-1]["halves"] = h
    return out


def keep(maps: list[dict]) -> dict:
    """rules' "maps" and, out of them, "lives": every map's, in time order."""
    return {"lives": [x for m in maps for x in m.pop("lives")], "maps": maps}


def _weekly_dm() -> tuple[int, int | None] | None:
    try:
        ds = drillplan.read(DRILLS)["drills"]
    except (OSError, json.JSONDecodeError, KeyError):
        return None
    return next((w for d in ds if d.get("id") == "dm" and (w := today.weekly(d))), None)


def _day_minutes(day: date) -> int:
    """The DM day's minutes: its share of the plan week's hours (today.day_minutes), else the drill's own."""
    try:
        from coach.gui_data import load_tracker
        plan = drillplan.read(DRILLS)
        return today.day_minutes(plan, load_tracker()["sessions"], day) or next(
            d["minutes"] for d in plan["drills"] if d.get("id") == "dm")
    except (OSError, ValueError, KeyError, StopIteration):
        return 0


def _long(maps: list[dict]) -> list[dict]:
    return [m for m in maps if m.get("min", 0) * 60 >= JUDGE_S]


def blocks(maps: list[dict]) -> int:
    """The block's maps played: MAP_S of live minutes each, on whatever maps (in tenths of a
    minute, as "min" is kept: float sums would lose a map at an exact 40.0)."""
    return sum(round(m["min"] * 10) for m in _long(maps)) // (MAP_S // 6)


def weekly(a: dict, maps: list[dict]) -> dict | None:
    """rules["weekly"] on the DM's own weekday (by the plan day it is for), else None."""
    day, w = a.get("for") or a.get("date"), _weekly_dm()
    if not day or not w or date.fromisoformat(day).weekday() != w[0]:
        return None
    rows = {h.get("started", 0): h for h in history.load()  # by start: a session kept twice counts once
            if h.get("drill") == "dm" and (h.get("for") or h.get("date")) == day
            and h.get("started", 0) < a.get("started", 0)}
    every = [m for h in rows.values() for m in ((h.get("evidence") or {}).get("rules") or {}).get("maps") or []] + maps
    judged = [m["kept"] for m in _long(every) if m.get("kept") is not None]
    mins = w[1] if w[1] is not None else _day_minutes(date.fromisoformat(day))  # no minutes of its own: the day's share
    return {"of": round(mins * 60 / MAP_S), "played": blocks(every), "judged": len(judged), "kept": sum(judged)}


def line(rules: dict) -> str:
    """The review line's part: each map's moving first shots (hs %, rule "hs"), and the block.
    A map under JUDGE_S live is too short to judge: not in "maps kept" nor its count; a map of
    no kill (coach.dmnokill) or of "kept" None is not either, it is named "not judged"."""
    out, maps = "", _long(rules.get("maps") or [])
    if len(maps) > 1:
        hs, kills = rules.get("rule") == "hs", [m for m in maps if not dmnokill.none(m)]

        def val(m: dict) -> str:
            v = (100 * m["hs"] / m["kills"] if m.get("kills") else None) if hs else m.get("moving_pct")
            return "-" if v is None else f"{v:.0f}"
        if judged := [m for m in kills if m.get("kept", False) is not None]:
            out += (f"; maps kept {sum(m.get('kept') is True for m in judged)}/{len(judged)}: "
                    + "/".join(val(m) for m in judged) + (" % hs" if hs else " % moving"))
        out += "".join(f"; map {n} not judged ({m.get('first_shots', 0)} first shots)"
                       for n, m in enumerate(maps, 1) if m in kills and m not in judged)
        out += dmnokill.line(maps)
    out += "".join(f"; map {n} by halves {dmlives.text(m['halves'])}" for n, m in enumerate(maps, 1)
                   if any(p.get("kills") or p.get("deaths") for p in m.get("halves") or []))  # old: no counts
    if w := rules.get("weekly"):
        kept = f"{w['kept']} of {w['judged']} judged maps kept" if "judged" in w else f"{w['kept']} kept"  # old: no count
        out += f"; weekly: {w['played']} of {w['of']} maps played, {kept}"
    return out
