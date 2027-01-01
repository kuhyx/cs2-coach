"""Strafe drill: the tap-and-click reps are played with the rifle that moves most in Deathmatch (idea 1798833806-4,
StrafeDrill.TapGun.cs). The early click is mostly an M4A1-S problem (31-39 % moving first shots on its maps against
the AK's 14-36 %), while the tap reps took whatever gun their mid-range spot had (a P250 in his 2026-12-30 Dust 2
session), so the easy reps did not carry over.

pick(): per rifle, the median moving share of its last MAPS judged Deathmatch maps (coach.dmmaps: "kept" not None,
not too short; "gun" from coach.dmside, older maps name none). The higher of two rifles that both have MAPS such maps,
if it leads by LEAD points or more; else None, and the spot's own gun stays. The session carries it as "tap_gun"
{"weapon", "limit": that gun's speed limit}; flow is another drill and stays on the AK."""
from __future__ import annotations

import statistics
from pathlib import Path

from coach import dmmaps, history
from coach.peekreplay import RIFLES, limit

MAPS = 3
LEAD = 5.0  # points of moving first shots
TEST_GUN = "weapon_m4a1_silencer"  # the self-test's
CHECK = "every tap-and-click rep was played with the session's tap gun, at its speed limit"


def gun(weapon: str) -> dict:
    return {"weapon": weapon, "limit": limit(weapon)}


def pick(path: Path | None = None) -> dict | None:
    """The tap gun from the history (`path`: history.HISTORY), or None: the spot's own."""
    # by start: a session kept twice counts once
    rows = {r.get("started", 0): r for r in history.load(path) if r.get("drill") == "dm" and not r.get("test")}
    shares: dict[str, list[float]] = {}
    for _, r in sorted(rows.items()):
        for m in ((r.get("evidence") or {}).get("rules") or {}).get("maps") or []:
            if (m.get("gun") in RIFLES and m.get("kept") is not None and m.get("min", 0) * 60 >= dmmaps.JUDGE_S
                    and m.get("moving_pct") is not None):
                shares.setdefault(m["gun"], []).append(m["moving_pct"])
    most = sorted(((statistics.median(s[-MAPS:]), g) for g, s in shares.items() if len(s) >= MAPS), reverse=True)
    return gun(most[0][1]) if len(most) > 1 and most[0][0] - most[1][0] >= LEAD else None


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (its session has TEST_GUN)."""
    taps = [r for r in reps if r.get("kind") == "tap" and "result" in r]
    want = gun(TEST_GUN)
    return [(CHECK, bool(taps) and all(r.get("weapon") == want["weapon"] and abs(r.get("limit", 0) - want["limit"]) < 0.05
                                       for r in taps))]
