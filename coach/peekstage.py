"""Every peek enemy has 100 HP, 100 armor and a helmet, on every spot (plugins/PeekReplay/PeekReplay.Enemy.cs).

kuhy, 2026-12-19: "max hp and armor and helmet and everything always for enemy"; 2027-01-02: "ALL OPPONENTS should have
100% hp and 100% armor and helmet and I should be permanently 1 hp". The stage ladder of 2026-12-20 (idea 1797684198-0:
no helmet and a slower killer after 6 reps without a win) broke it and is gone. Its old rows still carry "stage": a rep
below TOP was the easier duel, so score() leaves it out of head_first_pct ("low_reps" and "low_head_first" apart).

checks() is the e2e's: the killer's armor and helmet, read off his pawn in every rep.
"""
from __future__ import annotations

TOP = 1  # an old row's full duel; a row without "stage": that too
FULL = "every rep's killer had 100 armor and a helmet, and no rep had an easier stage"


def stage(r: dict) -> int:
    """A rep row's stage (old rows; TOP since 2027-01-02)."""
    s = r.get("stage")
    return s if isinstance(s, int) else TOP


def top(r: dict) -> bool:
    """A rep against the full enemy."""
    return stage(r) >= TOP


def low(reps: list[dict]) -> dict:
    """score()'s old reps below the top: how many, and their head-first wins."""
    lo = [r for r in reps if not top(r)]
    return {"low_reps": len(lo), "low_head_first": sum(bool(r.get("won") and r.get("head_first")) for r in lo)}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: no weaker enemy."""
    return [(FULL, bool(reps) and all(r.get("killer_armor") == 100 and r.get("killer_helmet") is True and "stage" not in r
                                      for r in reps))]
