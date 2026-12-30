"""The same wrong aim twice (NadeDrill SameAim.cs, review 1798454969: Window's throws 54 and 59 were aimed
within 0.7° of each other, 7.2° and 7.3° left, but burst 880 u apart, so nothing said so).

A counted blind miss (first throws too; not shown, rushed, stuck, suspect or another lineup's) keeps its
release aim until a blind throw of its lineup lands. A new one within WITHIN of a kept one on both axes
and OFF or more (hypot) off the lineup arms the refind whatever the height error (coach.naderefind), its
result's second sentence is "Same wrong spot: 7° RIGHT" and its row says "same_aim": true.
"""
from __future__ import annotations

import math

from coach.nadeproven import within

WITHIN = 1.0   # SameAim.Within
OFF = 3.0      # SameAim.Off


def _counted(r: dict) -> bool:
    return (r.get("view") == "blind" and "landed" in r and r.get("how") != "stuck"
            and not any(r.get(k) for k in ("shown", "rush", "suspect", "wrong_lineup")))


def flags(rows: list[dict]) -> list[bool]:
    """Per row of `rows` (in order): a blind miss at a wrong aim released before. Aims against his own
    picture ("aim_ref": "own") are kept apart from the book's."""
    kept: dict[tuple, list] = {}
    out = []
    for r in rows:
        hit = False
        if _counted(r):
            key = (r.get("label"), r.get("aim_ref") == "own")
            if r["landed"]:
                kept = {k: v for k, v in kept.items() if k[0] != key[0]}
            elif all(isinstance(r.get(k), (int, float)) for k in ("dpitch", "dyaw")):
                aim = (r["dpitch"], r["dyaw"])
                seen = kept.setdefault(key, [])
                hit = math.hypot(*aim) >= OFF - 1e-9 and any(within(a, aim, WITHIN + 1e-9) for a in seen)
                seen.append(aim)
        out.append(hit)
    return out
