"""Old bias lines expire and name their lineup (review 1797758181: "your blind misses: 3/3 HIGH"
stayed on the HUD for about 25 laps with no new miss, then switched to LEFT; a stale warning
teaches him to ignore the line).

coach.nadebias.line (the plugin's Bias.Line, BiasStale.cs) shows no line once CLEAN blind throws
in a row landed since its newest counted miss (a big miss, or one without its error, breaks the
run: the latter is not among his blind throws at all), or once that miss is more than STALE_S
old (its row's "t", wall clock; a row without one, the self-test's staged misses, never goes
stale). The line names the lineup most of the misses going its way came from (a tie: the newest
one's), its short name (short()): "Car Bottom Flash: 3 misses HIGH (avg 1°): check the height
anchor", "+ 1 more" after it when they came from more lineups. It still replaces the technique
line (the HUD budget: no new line).
"""
from __future__ import annotations

import re

CLEAN, STALE_S = 8, 600.0   # the plugin's BiasStale.Clean, StaleS
SIDE = re.compile(r"^(CT|T) ")


def short(label: object) -> str:
    """The lineup's name without its technique and setup notes in brackets and its side:
    "CT A Car Bottom Flash(Pistol Round Setup) (stand still, left click)" -> "A Car Bottom Flash"."""
    text = str(label or "")
    name = SIDE.sub("", " ".join(re.sub(r"\([^)]*\)", " ", text).split()))
    return name or text


def expired(after: list[dict], newest: dict, now: float | None) -> bool:
    """`after`: his blind throws after `newest`, the line's newest miss; `now`: unix time (None: no age)."""
    run = best = 0
    for r in after:
        run = run + 1 if r.get("landed") is True else 0
        best = max(best, run)
    t = newest.get("t")
    return best >= CLEAN or (isinstance(t, (int, float)) and isinstance(now, (int, float)) and now - t > STALE_S)


def named(way: list[dict]) -> str:
    """"<lineup>: 3 misses" over `way` (oldest first), the misses going the line's way."""
    count: dict[str, int] = {}
    for r in way:
        count[short(r.get("label"))] = count.get(short(r.get("label")), 0) + 1
    top = max(count.values())
    name = [short(r.get("label")) for r in way if count[short(r.get("label"))] == top][-1]
    more = f" + {len(count) - 1} more" if len(count) > 1 else ""
    return f"{name}{more}: {len(way)} miss{'es' if len(way) > 1 else ''}"


def now(rows: list[dict]) -> float | None:
    """The newest row's "t" (score()'s moment), None without one."""
    ts = [r["t"] for r in rows if isinstance(r, dict) and isinstance(r.get("t"), (int, float))]
    return max(ts) if ts else None
