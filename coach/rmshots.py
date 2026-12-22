"""Recoil Master's shots are his rifle sprays, not his mouse1 presses (idea 1797797687-2).

Review 1797797687: coach.practice counted all 354 mouse1 presses as shots, the board's buttons
(shot at, the map logs 0/1 and 0/2 "sprays") and knife swings among them, so 20 clicks would have
met min_shots without one spray. On this map the shots are the review's rifle sprays
(coach.sprayholds.count: holds of rmactive.HOLD_S or more pressed with a rifle in hand, GSI's
guns_t), the same count the review gets; the presses stay as "clicks", as a server spray drill's
(coach.serverdrills.evidence). coach.rmladder.score sets them before the active minutes, which
redo verified from ok_shots.
"""
from __future__ import annotations

from coach import rmladder, sprayholds


def apply(ev: dict, evs: list[tuple[float, str, str]], wins: list[tuple[float, float]]) -> int:
    """Sets clicks, shots (his rifle sprays), shots_of, ok_shots, countable and verified."""
    hs = [h for h in rmladder.holds([x for x in evs if x[1] in ("b+", "b-")]) if any(a <= h[0] <= b for a, b in wins)]
    n = sum(g["sprays"] for g in sprayholds.count(hs, ev.get("guns_t") or [])["guns"].values())
    ev.setdefault("clicks", ev.get("shots", 0))
    ev |= {"shots": n, "shots_of": "sprays", "ok_shots": n >= ev.get("need_shots", 0)}
    ev["countable"] = bool(ev.get("seen_map")) and ev["ok_shots"]
    ev["verified"] = ev["countable"] and bool(ev.get("ok_time"))
    return n
