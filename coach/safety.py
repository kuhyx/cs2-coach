"""No shooting between reps (idea 1797519772-8; review 1797519772: 143 of his 239 shots in the
crosshair drill were idle, fired in the pause instead of reading the board).

While no rep runs a drill's plugin holds his weapons safe (plugins/DrillCore/Safety.cs): its guns
empty and every attack pushed past the tick, the knife's too. Each rep row tells the pause before
it: "idle" (his attack presses then), "idle_fired" (shots that still went off) and "idle_armed"
(he could fire as the rep began, before its fresh gun). The self-test's bot "presses" attack once
in a pause. Any drill whose plugin uses Safety can add checks() to its self-test checks.
"""
from __future__ import annotations


def _reps(reps: list[dict]) -> list[dict]:
    return [r for r in reps if "result" in r and "idle" in r]


def safe_ok(reps: list[dict]) -> bool:
    """Every pause after the first rep ended with nothing he could fire and no shot gone off (the
    first rep's start may come before his first held tick)."""
    rs = _reps(reps)
    return len(rs) > 1 and all(r.get("idle_fired") == 0 and r.get("idle_armed") is False for r in rs[1:])


def pressed_ok(reps: list[dict]) -> bool:
    """A press between reps was counted as idle (the self-test's one)."""
    return any((r.get("idle") or 0) >= 1 for r in _reps(reps))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    name = ("no shooting between reps: each pause ended with his gun empty and locked, no shot gone off "
            "(rows \"idle_armed\" false, \"idle_fired\" 0)")
    return [(name, safe_ok(reps)),
            ("an attack press between reps counts as idle (row \"idle\")", pressed_ok(reps))]
