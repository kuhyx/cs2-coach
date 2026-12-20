"""The peek drill's self-test of a spot that came back from rest (plugins/PeekReplay/Back.cs), [1797684198-2].

The rule is coach.peekpool's (came_back): a rested spot whose recheck was lost, or won body first or on the move,
is in the pool again and first in its next session; it rests again after the same 2 clean sessions in a row.
The self-test seeds history that rested its first spot and then lost the recheck (seed), so the session's first
spot came back "lost": every row of it logs "back_from_rest" "lost", no other row does, and its first rep is the
session's first. The plugin shows "came back from rest: recheck lost" on the spot's line until its first rep.
"""
from __future__ import annotations

from datetime import date, timedelta

WHY = "lost"
CHECK = (f"a spot back from rest comes first: every row of the first rep's spot logs back_from_rest {WHY}, no other row does")


def seed(mp: str, label: str, today: date | None = None) -> list[dict]:
    """His earlier sessions of the self-test's first spot: 2 clean (rested), then a recheck with a lost rep."""
    day = today or date.today()

    def sess(back: int, result: str) -> dict:
        return {"date": (day - timedelta(days=back)).isoformat(), "map": mp,
                "rows": [{"label": label, "result": result, "counted": result == "won"}] * 2}
    return [sess(3, "won"), sess(2, "won"), sess(1, "lost")]


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: the first spot's rows say why it came back, the other rows say nothing."""
    first = reps[0].get("label") if reps else None
    return [(CHECK, first is not None and all((r.get("back_from_rest") == WHY) == (r.get("label") == first) for r in reps))]
