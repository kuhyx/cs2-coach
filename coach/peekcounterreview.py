"""The review's peeks line per session: head first, moving and the counter-strafe check together (coach.peekcounter)."""
from __future__ import annotations

from coach import peekburst, peekcounter


def facts(h: list[dict]) -> list[str]:
    """One line per peeks session of `h` (the last 5, a drill's history) with a stop from movement measured."""
    return [f"{x.get('date') or ''}: {ln}" for x in h[-5:] if x.get("drill") == "peeks"
            and (ln := peekcounter.line(peekburst.score(x.get("rows") or [])))]
