"""Rule deathmatch under "tap": his headshots checked too (review 1797584299: under "tap" the
headshot check ran only for the "hs" rule, so a drop from 55.8 % to 37.2 % headshots went
unflagged while raw kills rose; unchecked, the tap rule can decay into faster bodyshot trades).

pct(): "hs_pct", his headshot kills of his own guns' kills (rules["hs_pct"], the session's).
baseline(): the median of his last BASE_N DM sessions before this one that measured it (their
"hs_pct", GSI's headshots of all kills before it was kept), None with none.
check(): "headshot kills (%)", next to the counter-strafe check, at least
max(HS_FLOOR, baseline - BASE_DROP). Info until he has HARD_AFTER kept tap
sessions that were verified (a partial is not one, review 1798637763), then hard.
line(): the review line's "; HS 37 % (baseline 53 %)", under "tap" only (judge keeps "hs_baseline" then).
"""
from __future__ import annotations

import statistics

from coach.dmrule import session

CHECK = "headshot kills (%)"
HS_FLOOR = 40.0               # % the limit never goes under (coach.report.TARGETS' hs_pct)
BASE_N = 5                    # his last DM sessions: the baseline's median
BASE_DROP = 10.0              # % under his baseline still kept
HARD_AFTER = 2                # verified kept tap sessions: the check counts from then on


def pct(own: list) -> float | None:
    """His own guns' headshot kills in % of their kills (gun_kills' [kills, hs, ...]), None: none."""
    kills = sum(c[0] for c in own)
    return round(100 * sum(c[1] for c in own) / kills, 1) if kills else None


def _before(a: dict, past: list[dict]) -> list[dict]:
    return [h for h in past if h.get("drill") == "dm" and h.get("started", 0) < a.get("started", 0)]


def baseline(a: dict, past: list[dict]) -> float | None:
    """The median headshot % of his last BASE_N DM sessions before `a` that measured it."""
    vals = []
    for h in _before(a, past):
        ev = h.get("evidence") or {}
        v = (ev.get("rules") or {}).get("hs_pct")
        if (v := session(ev)["hs_pct"] if v is None else v) is not None:
            vals.append(v)
    return round(statistics.median(vals[-BASE_N:]), 1) if vals else None


def hard(a: dict, past: list[dict]) -> bool:
    """HARD_AFTER verified kept tap sessions before `a`."""
    rules = [ev.get("rules") or {} for h in _before(a, past) if (ev := h.get("evidence") or {}).get("verified")]
    return sum(r.get("rule") == "tap" and r.get("kept") is True for r in rules) >= HARD_AFTER


def check(value: float | None, base: float | None, is_hard: bool) -> dict:
    """The tap rule's headshot check (dmdrill's check format), unjudged if unmeasured or info."""
    limit = max(HS_FLOOR, round(base - BASE_DROP, 1)) if base is not None else HS_FLOOR
    ok = None if value is None or not is_hard else value >= limit
    return {"what": CHECK, "value": value, "limit": limit, "higher": True, "ok": ok} | ({} if is_hard else {"info": True})


def line(rules: dict) -> str:
    """The review line's part, "" unmeasured or not under "tap" (no "hs_baseline" key)."""
    if (v := rules.get("hs_pct")) is None or "hs_baseline" not in rules:
        return ""
    base = rules.get("hs_baseline")
    return f"; HS {v:.0f} %" + (f" (baseline {base:.0f} %)" if base is not None else "")
