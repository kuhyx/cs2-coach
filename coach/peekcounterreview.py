"""The review's peeks line per session: head first, moving and the counter-strafe check together (coach.peekcounter),
then a line with the side its first bullets pass (coach.peeksideways)."""
from __future__ import annotations

from coach import peekburst, peekcounter, peeksideways


def facts(h: list[dict]) -> list[str]:
    """The lines of the peeks sessions of `h` (the last 5, a drill's history): each with a stop from movement
    measured, then each with a traced first bullet."""
    return [f"{x.get('date') or ''}: {ln}" for x in h[-5:] if x.get("drill") == "peeks"
            and (ln := peekcounter.line(peekburst.score(x.get("rows") or [])))] + peeksideways.facts(h)
