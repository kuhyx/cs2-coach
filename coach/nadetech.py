"""New lineups taught by technique, in kuhy's own order (review 1797595598: standing left-click
lineups landed 4/8, standing jumpthrows 1/6; kuhy 2026-12-18: master regular throws, crouch
throws, jumpthrows and crouch jumpthrows first; plan() took new ones by difficulty, so a
jumpthrow came second).

Technique (of()): 0 stand still, left click; 1 crouch; 2 standing jumpthrow; 3 crouch jumpthrow;
4 right or both click. coach.nadeplan.plan() takes never-thrown lineups by technique first, and
only up to the current one: technique k+1 unlocks when NEED lineups of technique k are at "call"
(fewer when the map has fewer of it that may be served; none: on to the next). Lineups under way
go on whatever their technique; a set's (coach.nadesets) never-thrown sibling of a locked
technique waits, as an alternate way does (coach.nadeways). Each lineup served carries the
current technique, "technique": "standing throws, 1/3 at call"; the NadeDrill plugin
(Technique.cs) shows "Technique: standing throws, 1/3 at call" on the HUD (not in the call view).
With every technique unlocked it is left out.
"""
from __future__ import annotations

NAMES = ["standing throws", "crouch throws", "jumpthrows", "crouch jumpthrows", "right and both click throws"]
NEED = 3   # lineups of a technique at "call" before the next unlocks


def of(s: dict) -> int:
    """A book lineup's technique, 0 to 4 (see the module)."""
    if (s.get("click") or "left") != "left":
        return 4
    return 2 * (s.get("how") == "jumpthrow") + ((s.get("move") or "standing") == "crouching")


def current(book: list[dict], at: dict[str, str], wait: set[str]) -> tuple[int, str | None]:
    """(the highest technique unlocked, its HUD text "standing throws, 1/3 at call"; None when
    every one is unlocked). `at`: label -> stage; `wait`: labels that may not be served (an
    alternate way), counted only once at "call"."""
    for k, name in enumerate(NAMES):
        pool = [s for s in book if of(s) == k and (s["label"] not in wait or at[s["label"]] == "call")]
        need, n = min(NEED, len(pool)), sum(at[s["label"]] == "call" for s in pool)
        if n < need:
            return k, f"{name}, {n}/{need} at call"
    return len(NAMES) - 1, None
