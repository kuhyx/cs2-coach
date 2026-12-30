"""Rule deathmatch under "tap": his headshots checked too (review 1797584299: under "tap" the
headshot check ran only for the "hs" rule, so a drop from 55.8 % to 37.2 % headshots went
unflagged while raw kills rose; unchecked, the tap rule can decay into faster bodyshot trades).

Each rifle on its own (review 1798462069: one mixed 42.4 % hid an AK map at 89 % and an M4A1-S map
at 23 %, weak even for that gun, and Valve picks his side). One bullet to a helmeted head kills
with the AK, not with the M4A1-S (92 damage), so he gets about 62 % headshot kills with the one
and 35 % with the other.

A rifle's maps are those of rules["maps"] with that "gun" (coach.dmside) and MIN_KILLS kills or
more; a map's share is over all its kills, the few with a pistol or knife too.

rifles(): rules["hs_rifles"] = {rifle: {"pct": the headshot % over this session's maps with it,
"baseline": the median of his last BASE_N maps with it from earlier DM sessions, None with none}};
a rifle with no such map this session is left out.
checks(): "AK headshot kills (%)", one per rifle, next to the counter-strafe check, at least
max(its floor, baseline - BASE_DROP). Info until he has HARD_AFTER kept tap
sessions that were verified (a partial is not one, review 1798637763), then hard.
line(): the review line's "; HS AK 90 % (baseline 72 %), M4A1-S 23 % (baseline 44 %)", under "tap" only.
said(): the same of one finished map, on his console (coach.dmstep.console).
"""
from __future__ import annotations

import statistics

from coach.dmoffgun import NAMES

FLOORS = {"weapon_ak47": 40.0}  # % a rifle's limit never goes under (coach.report.TARGETS' hs_pct)
FLOOR = 25.0                  # ... the M4A1-S and any other rifle: no one-bullet kill on a helmet
MIN_KILLS = 10                # on a map: fewer say nothing about his aim with its rifle
BASE_N = 10                   # his last maps with the rifle: the baseline's median (30 kills swing by 9 points)
BASE_DROP = 10.0              # % under his baseline still kept
HARD_AFTER = 2                # verified kept tap sessions: the check counts from then on


def _name(gun: str) -> str:
    return NAMES.get(gun, gun.removeprefix("weapon_"))


def _maps(maps: list[dict] | None, gun: str | None = None) -> list[dict]:
    """The maps with a rifle known (this one) and enough kills."""
    return [m for m in maps or [] if m.get("gun") and gun in (None, m["gun"]) and (m.get("kills") or 0) >= MIN_KILLS]


def _pct(ms: list[dict]) -> float:
    return round(100 * sum(m["hs"] for m in ms) / sum(m["kills"] for m in ms), 1)


def _before(a: dict, past: list[dict]) -> list[dict]:
    return [h for h in past if h.get("drill") == "dm" and h.get("started", 0) < a.get("started", 0)]


def baseline(a: dict, past: list[dict], gun: str) -> float | None:
    """The median headshot % of his last BASE_N maps with this rifle in DM sessions before `a`."""
    vals = [_pct([m]) for h in _before(a, past)
            for m in _maps(((h.get("evidence") or {}).get("rules") or {}).get("maps"), gun)]
    return round(statistics.median(vals[-BASE_N:]), 1) if vals else None


def rifles(a: dict, maps: list[dict], past: list[dict]) -> dict[str, dict]:
    """rules["hs_rifles"] (the module doc), in the order he played them."""
    return {g: {"pct": _pct(_maps(maps, g)), "baseline": baseline(a, past, g)}
            for g in dict.fromkeys(m["gun"] for m in _maps(maps))}


def hard(a: dict, past: list[dict]) -> bool:
    """HARD_AFTER verified kept tap sessions before `a`."""
    rules = [ev.get("rules") or {} for h in _before(a, past) if (ev := h.get("evidence") or {}).get("verified")]
    return sum(r.get("rule") == "tap" and r.get("kept") is True for r in rules) >= HARD_AFTER


def checks(hs: dict[str, dict], is_hard: bool) -> list[dict]:
    """The tap rule's headshot checks (dmdrill's check format), unjudged while info."""
    out = []
    for gun, r in hs.items():
        limit = max(FLOORS.get(gun, FLOOR), round((r["baseline"] or 0) - BASE_DROP, 1))
        out.append({"what": f"{_name(gun)} headshot kills (%)", "value": r["pct"], "limit": limit, "higher": True,
                    "ok": r["pct"] >= limit if is_hard else None} | ({} if is_hard else {"info": True}))
    return out


def _text(gun: str, pct: float, base: float | None) -> str:
    return f"{_name(gun)} {pct:.0f} %" + (f" (baseline {base:.0f} %)" if base is not None else "")


def line(rules: dict) -> str:
    """The review line's part, "" with no rifle measured or not under "tap"."""
    if hs := rules.get("hs_rifles"):
        return "; HS " + ", ".join(_text(g, r["pct"], r["baseline"]) for g, r in hs.items())
    if (v := rules.get("hs_pct")) is None or "hs_baseline" not in rules:
        return ""
    base = rules["hs_baseline"]  # a session from before the rifles were apart: one mixed number
    return f"; HS {v:.0f} %" + (f" (baseline {base:.0f} %)" if base is not None else "")


def said(n: int, m: dict, rules: dict) -> str | None:
    """Map 1 HS AK 90 % (baseline 72 %): his finished map n, None with too few kills or not under "tap"."""
    if not _maps([m]) or not (r := (rules.get("hs_rifles") or {}).get(m["gun"])):
        return None
    return f"Map {n} HS {_text(m['gun'], _pct([m]), r['baseline'])}"
