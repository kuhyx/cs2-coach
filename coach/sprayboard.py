"""Recoil Master's sprays split at each change of the map's board (idea 1798655993-4).

Review 1798655993: "M4A4 75%: 79 of 123" hid the session's main event, 80 % clean until he shot two board
buttons and 44 % after; the first 5 and last 15 (coach.sprayholds) don't show it either. And two of its 11
stills went to the M4A1-S as "worst" and "best" when both were 20 of 20.

A change is what arms the ladder's next clear (coach.rmladder.arms): a shot at the board or a press of the
board's key; coach.sprayframes.sprays marks the first spray after one "board". A shot the map's rows do not
count in "off" splits nothing. Whole magazines only, as in the review's hits.
"""
from __future__ import annotations

from itertools import groupby, pairwise

from coach import rmladder

LEAST = 5   # whole magazines on each side to call a change's drop: two buttons with one spray between are one change


def clean(r: dict) -> bool:
    return r["in"] >= r["of"]


def stretches(rs: list[dict]) -> dict[tuple, list[list[dict]]]:
    """(gun, bullet time) -> its whole-magazine sprays of rs (in time order), one list per stretch."""
    n, by = 0, {}
    for r in rs:
        n += bool(r.get("board"))
        if r["of"] >= rmladder.MAG.get(r.get("gun") or "", 20):
            by.setdefault((r.get("gun"), r.get("bt")), {}).setdefault(n, []).append(r)
    return {k: list(v.values()) for k, v in by.items()}


def entry(g: list[dict], at_s: int | None) -> dict:
    """One stretch in the review's brief."""
    return {"at_s": at_s, "full": len(g), "clean": sum(map(clean, g)),
            "longest_without_clean": max((len(list(run)) for ok, run in groupby(map(clean, g)) if not ok), default=0)}


def drop(rs: list[dict]) -> tuple[dict, list[dict], list[dict]] | None:
    """The change with the biggest fall in clean rate: its first failed spray, the stretch before it and
    the one after (each of LEAST or more). None: no stretch was worse than the one before it."""
    falls = [(sum(map(clean, a)) / len(a) - sum(map(clean, b)) / len(b), a, b)
             for groups in stretches(rs).values() for a, b in pairwise(g for g in groups if len(g) >= LEAST)]
    fall, a, b = max(falls, key=lambda f: f[0], default=(0, [], []))
    return (next(r for r in b if not clean(r)), a, b) if fall > 0 else None
