"""No spare lineups: pull from the next technique, then the next map (review 1797758181: the plan
said spares 0, his 4 Dust2 flashes were passed 3.6 minutes in, and the 39 blind laps of them after
that could never move the gate, about 20 minutes of the block).

When coach.nadespare.spares() finds none of the unlocked technique, the spares are the next
technique's never-thrown lineups (ahead(): crouch throws after standing ones; a technique with none
on the map is passed over, as coach.nadetech does). Still none, the session says why
("spares_why", and "why" in its "plan"): NEXT_MAP when another of the drill's maps is left today
(coach.refill.more's "more_maps"): every spot done, the NadeDrill plugin (NoSpare.cs) ends it
"complete" and coach.refill starts the drill on the next map for the minutes left; NONE when none is:
the blind laps go on only until every spot has landed at "call" this session, then "complete".
"""
from __future__ import annotations

from coach import nadespare, nadetech

NEXT_MAP = "next_map"   # NadeDrill NoSpare.cs WhyNextMap
NONE = "no_spares"      # NadeDrill NoSpare.cs WhyNoSpares


def ahead(ss: list[dict], rows: list[dict], pick: list[dict], n: int = nadespare.SPARES) -> list[dict]:
    """Up to `n` spares of the next technique past the unlocked one that has a never-thrown lineup."""
    for up in range(1, len(nadetech.NAMES)):
        if sp := nadespare.spares(ss, rows, pick, n, up):
            return sp
    return []


def why(sp: list[dict], more_maps: bool) -> str | None:
    """Why a session has no spares (None: it has some)."""
    return None if sp else NEXT_MAP if more_maps else NONE


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (staged NONE, its spots never at "call"): no early end, the "no_spares" row
    only once every lineup thrown landed at call on its own."""
    called = {r.get("label") for r in reps if r.get("stage") == "call" and r.get("landed") and not r.get("shown")}
    thrown = {r.get("label") for r in reps if "landed" in r}
    ended = any(r.get("event") == "spares" and r.get("why") == NONE for r in reps)
    return [("no spares: the session ends early only once every lineup landed at call", bool(thrown) and (not ended or thrown <= called))]
