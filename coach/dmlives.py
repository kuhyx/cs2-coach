"""Rule deathmatch: every life logged, and what each half of a map held (review 1798640852: 12 kills
and 10 deaths in the first 2:35, 6 and 13 in the last 1:54, median life 14.0 s then 6.8 s, was in no
field and had to be worked out from timestamps and one still).

A life runs from the map's start or a respawn to his death: the death is the GSI post that
coach.session_math.death_times names, the respawn the end of coach.dmdead's span over it (none: GSI
showed no death screen, the next life starts at once). Its seconds are played time (the map's windows,
so time out of CS2 does not count). The map's last life is cut by its end, not by a death: logged,
but in no median.

rules["lives"] (kept by coach.dmmaps), one short list per life, the fields of FIELDS in that order:
start (unix s), seconds, kills, headshot kills, then first shots by class.

numbers() gives a half's (coach.dmmaps.halves) kills, deaths, headshot % of the kills and median
seconds of the lives that ended in it; text() is the review line's and his console's sentence.
"""
from __future__ import annotations

import bisect
from statistics import median
from typing import NamedTuple

from coach.session_math import death_times, on_live

CLASSES = ("counter", "release", "still", "moving")
FIELDS = ("start", "s", "kills", "hs", *CLASSES)
Win = tuple[float, float]


class Walk(NamedTuple):
    lives: list[tuple[float, float, bool]]  # (start, end, ended by a death)
    kills: list[tuple[float, int, int]]     # (post time, kills, headshot kills) each counter rise
    wins: list[Win]


def _played(wins: list[Win], lo: float, hi: float) -> float:
    return sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in wins)


def _kills(a: dict, samples: list[dict]) -> list[tuple[float, int, int]]:
    """As coach.dmopen.gun_kills counts them, so the halves add up to the map's kills."""
    out: list[tuple[float, int, int]] = []
    prev: tuple[int, int] | None = None
    for s in samples:
        k, h = s.get("kills"), s.get("rhs")
        if not s.get("me") or not on_live(a, s) or not isinstance(k, int):
            prev = None
            continue
        h = h if isinstance(h, int) else 0
        if prev is not None and k > prev[0]:
            out.append((s["t"], k - prev[0], max(0, h - prev[1])))
        prev = (k, h)
    return out


def walk(a: dict, samples: list[dict], dead: list[Win], wins: list[Win]) -> Walk:
    """One map's lives and kills (`samples`, `dead`: the session's; `wins`: the map's)."""
    lo, hi = wins[0][0], wins[-1][1]
    lives: list[tuple[float, float, bool]] = []
    start = next((b for x, b in dead if x <= lo < b), lo)
    for d in death_times(a, samples):
        if not any(x <= d <= y for x, y in wins):
            continue
        span = next(((x, b) for x, b in dead if x - 1 <= d < b), None)
        end, again = (min(span[0], d), span[1]) if span else (d, d)
        lives.append((start, max(start, end), True))
        start = again
    if _played(wins, start, hi) > 0:
        lives.append((start, hi, False))
    return Walk(lives, [k for k in _kills(a, samples) if lo <= k[0] <= hi], wins)


def entries(w: Walk, shots: list[tuple[float, str]]) -> list[list[int]]:
    """rules["lives"] of one map; a kill in the post of his death or after it is the ended life's."""
    out = [[round(x), round(_played(w.wins, x, y)), 0, 0, *[0] * len(CLASSES)] for x, y, _ in w.lives]
    starts = [x for x, _, _ in w.lives]

    def of(t: float) -> list[int]:
        return out[max(0, bisect.bisect_left(starts, t) - 1)]
    if out:
        for t, k, h in w.kills:
            of(t)[2] += k
            of(t)[3] += h
        for t, c in shots:
            of(t)[FIELDS.index(c)] += 1
    return out


def numbers(w: Walk, lo: float, hi: float) -> dict:
    """The half from `lo` up to `hi` (not in it): seconds played, kills, deaths, headshot %, median life."""
    kills = [(k, h) for t, k, h in w.kills if lo <= t < hi]
    ended = [_played(w.wins, x, y) for x, y, died in w.lives if died and lo <= y < hi]
    n = sum(k for k, _ in kills)
    return {"s": round(_played(w.wins, lo, hi)), "kills": n, "deaths": len(ended),
            "hs_pct": round(100 * sum(h for _, h in kills) / n) if n else None,
            "life_s": round(median(ended), 1) if ended else None}


def text(h: list[dict]) -> str:
    """"(2:15 + 2:15): kills 12 then 6, …, moving 20 % then 30 %"."""
    def two(key: str, unit: str = "") -> str:
        return " then ".join("-" if p.get(key) is None else f"{p[key]:.0f}{unit}" for p in h)
    times = " + ".join(f"{p['s'] // 60}:{p['s'] % 60:02d}" for p in h)
    return (f"({times}): kills {two('kills')}, deaths {two('deaths')}, headshots {two('hs_pct', ' %')}, "
            f"median life {two('life_s', ' s')}, counter-strafed {two('counter_of_moving_stops_pct', ' %')}, "
            f"moving {two('moving_pct', ' %')}")
