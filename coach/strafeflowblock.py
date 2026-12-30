"""Counter-strafe flow: running into something is not a let-go (idea 1798649965-2; plugins/StrafeFlow/
StrafeFlow.Block.cs).

His stop 22 was "let_go" 16 ms after the key came up, from 198 u/s: most likely a wall or a prop, and
it reset his streak and counted toward the session. A self-paced run whose speed falls further in one
tick than friction and a counter tap can take it, with no counter key down, is no stop. Each self row
and the end row say "blocked": such runs so far. score() gives it (stats()) and the review's flow line
says it if there were any (line()). Without any (a row from before too) there is neither.
"""
from __future__ import annotations

FIELDS = ("blocked",)  # the self-test's row field for it


def stats(rows: list[dict]) -> dict:
    """score()'s "blocked": the highest count the stop rows and the end row say (it only grows);
    no key without any."""
    n = max((v for r in rows if isinstance(v := r.get("blocked"), int)), default=0)
    return {"blocked": n} if n else {}


def line(g: dict) -> str | None:
    """The review's flow line part; None without any."""
    n = g.get("blocked")
    return f"{n} runs blocked, not judged (ran into something)" if n else None
