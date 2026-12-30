"""No spare lineups: pull from the next technique, then the next map (review 1797758181: the plan
said spares 0, his 4 Dust2 flashes were passed 3.6 minutes in, and the 39 blind laps of them after
that could never move the gate, about 20 minutes of the block).

When coach.nadespare.spares() finds none of the unlocked technique, the spares are the next
technique's never-thrown lineups (ahead(): crouch throws after standing ones; a technique with none
on the map is passed over, as coach.nadetech does). Still none, the session says why
("spares_why", and "why" in its "plan"): NEXT_MAP when another of the drill's maps is left today
(coach.refill.more's "more_maps"): every spot done with 5 minutes or more left, the NadeDrill plugin (NoSpare.cs) ends it
"complete" and coach.refill starts the drill on the next map for the minutes left; NONE when none is:
the blind laps go on only until every spot has landed at "call" this session, then "complete".
"""
from __future__ import annotations

from coach import nadespare, nadetech

NEXT_MAP = "next_map"   # NadeDrill NoSpare.cs WhyNextMap
NONE = "no_spares"      # NadeDrill NoSpare.cs WhyNoSpares
DEAD = "dead_laps"      # NadeDrill Preview.cs WhyDeadLaps: the laps could not count


def ahead(ss: list[dict], rows: list[dict], pick: list[dict], n: int = nadespare.SPARES) -> list[dict]:
    """Up to `n` spares of the next technique past the unlocked one that has a never-thrown lineup,
    each a "preview" of its technique."""
    for up in range(1, len(nadetech.NAMES)):
        if sp := nadespare.spares(ss, rows, pick, n, up):
            return [x | {"preview": nadetech.NAMES[nadetech.of(x)]} for x in sp]
    return []


def left(ss: list[dict], rows: list[dict], pick: list[dict]) -> dict:
    """What is left of the map's book when a session has no spares, for the review: the lineups of
    the book `ss`, thrown, in the session, never thrown and held back (an alternate way of a
    landing, a lineup that blinded him)."""
    book = [s["label"] for s in ss if s.get("source") == "book"]
    thrown, here = {r["label"] for r in rows}, {x["label"] for x in pick}
    new = [x for x in book if x not in thrown and x not in here]
    ready = {x["label"] for x in nadespare.spares(ss, rows, pick, len(ss), len(nadetech.NAMES) - 1)}
    return {"book": len(book), "thrown": sum(x in thrown for x in book), "in_session": len(here),
            "never_thrown": len(new), "held_back": sum(x not in ready for x in new)}


def why(sp: list[dict], more_maps: bool) -> str | None:
    """Why a session has no spares (None: it has some)."""
    return None if sp else NEXT_MAP if more_maps else NONE


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (staged NONE, its spots never at "call"): no early end, the "no_spares" row
    only once every lineup thrown landed at call on its own."""
    called = {r.get("label") for r in reps if r.get("stage") == "call" and r.get("landed") and not r.get("shown")}
    thrown = {r.get("label") for r in reps if "landed" in r}
    ended = any(r.get("event") == "spares" and r.get("why") == NONE for r in reps)
    return [("no spares: the session ends early only once every lineup landed at call", bool(thrown) and (not ended or thrown <= called)),
            ("dead laps: the session ends on them only after laps of landed retests", bool(reps) and dead_ok(reps))]


def dead_ok(reps: list[dict]) -> bool:
    """A "dead_laps" row (Preview.cs) only after "laps" laps whose every rep landed as a retest, none
    served as a call: no row of the laps before it counted or missed."""
    at = next((i for i, r in enumerate(reps) if r.get("why") == DEAD), None)
    if at is None:
        return True
    laps = [i for i, r in enumerate(reps[:at]) if r.get("event") == "lap"]
    since = reps[laps[-reps[at]["laps"]]:at] if len(laps) >= reps[at]["laps"] > 0 else None
    return since is not None and all(r.get("landed") and r.get("retest") and r.get("view") != "call" for r in since if "landed" in r)
