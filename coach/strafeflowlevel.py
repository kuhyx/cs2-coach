"""Counter-strafe flow's levels (review 1797520644: harder once he's consistent): normal, fast, chain.

A row's level, and the self-test's check that the levels went up in turn (coach.strafeflow.test_checks).
Apart from coach.strafeflow so every file stays small enough to read whole.
"""
from __future__ import annotations

LEVELS = ("normal", "fast", "chain")


def level_of(r: dict) -> int:
    """A row's level (rows from before the levels: normal)."""
    lv = r.get("level")
    return min(max(lv, 0), len(LEVELS) - 1) if isinstance(lv, int) else 0


def test_checks(rs: list[dict]) -> list[tuple[str, bool]]:
    """Each level reached in turn, its streak started over, its best kept, chain with no rest."""
    lv = [level_of(r) for r in rs]
    firsts = [r for i, r in enumerate(rs) if i and lv[i] != lv[i - 1]]
    chain = [r.get("gap_ms") for r in rs if level_of(r) == 2]
    chain = [g for g in chain if g is not None] if chain.count(None) <= 1 else chain  # the cue after a !skip: no gap
    rested = [r["gap_ms"] for r in rs if level_of(r) < 2 and isinstance(r.get("gap_ms"), int)]
    kept = all(r.get("level_best") == max(q.get("streak", 0) for q in rs[:i + 1] if level_of(q) == level_of(r))
               for i, r in enumerate(rs))
    return [("80 % clean took him up to fast, then chain", lv == sorted(lv) and set(lv) == {0, 1, 2}),
            ("his streak started over at each level up", bool(firsts) and all(r.get("streak", 0) <= 1 for r in firsts)),
            ("his best streak was kept per level", bool(rs) and kept),
            ("chain cues came straight after the stop, no rest",
             bool(chain) and all(isinstance(g, int) and g <= 100 for g in chain)),
            ("normal and fast cues kept their rest", bool(rested) and all(g >= 600 for g in rested))]
