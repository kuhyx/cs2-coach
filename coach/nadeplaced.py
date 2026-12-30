"""The lineups drill's placed view (review 1798457114: 22 of 25 exact-angles throws left 0.9 to 7.7 degrees too low,
the steeper the lineup the more, and the drill blamed his mouse). The cause: the drill's teleport tilted his body with
the view, so his eye stood behind and below its place and the aim cross looked too low (plugins/DrillCore View.cs).
A row's "placed" has "ask" ([pitch, yaw] asked for), "queued" (the view change his client was sent), "next" and "view"
(his eye on the next tick and 0.1 s on), "body" (his body's pitch: 0 upright, null not read, so unknown and never
upright), "sets" (how often it was set) and "try" (the lineup's try he was placed for).
A throw from a view that never held is a row {"event": "view_fault", "spot", "label", "off", "placed"} with no "landed"
(NadeDrill Placed.cs): not his. A drift on a row without "ask" is from before the fix: the tilt is in it, so it says
nothing about his mouse (`his`).

The self-test: the row "view_test" has [asked, eye, body, queued] for a bot set to each of PITCHES and, last, the old
way, whose body must read tilted. The bot's eye is steered by the test; its body and the queued change are the game's."""
from __future__ import annotations

PITCHES = [-30.0, -45.0, -60.0, -75.0]   # the plugin's Placed.Pitches
DEG, BODY_DEG, SETS = 0.3, 1.0, 3        # Placed.Deg, BodyDeg, Sets
EVENT, TEST = "view_fault", "view_test"


def his(row: dict) -> bool:
    """The row's drift is a move of his mouse: counted from a view read back, no failed read of his body."""
    placed = row.get("placed")
    return isinstance(placed, dict) and "ask" in placed and placed.get("body", 0) is not None


def tilted(row: dict) -> bool:
    """A throw with the marks shown (the drill set his view) from before the fix: its aim is the tilt's, not his."""
    return bool(row.get("shown")) and not his(row)


def faults(rows: list[dict]) -> list[dict]:
    """The rows of throws from a view that never held."""
    return [r for r in rows if isinstance(r, dict) and r.get("event") == EVENT]


def _near(a: object, b: object, deg: float = DEG) -> bool:
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= deg


def upright(read: list) -> bool:
    """[asked, eye, body, queued]: the eye and the queued change as asked, the body with no pitch."""
    ask, eye, body, queued = read
    return _near(eye, ask) and _near(queued, ask) and _near(body, 0.0)


def held(placed: object) -> bool:
    """A row's "placed": the change sent is the one asked for, the view read back is too, the body upright."""
    if not isinstance(placed, dict) or not all(isinstance(placed.get(k), list) for k in ("ask", "queued", "view")):
        return False
    return _near(placed["queued"][0], placed["ask"][0]) and _near(placed["view"][0], placed["ask"][0]) \
        and _near(placed.get("body"), 0.0, BODY_DEG)


def exact(row: dict) -> bool:
    """A throw from the exact angles: it has a drift, or its view was set again (after the last fault in a row the throw
    goes on with no drift; his own aim is never set again)."""
    return row.get("drift") is not None or ((row.get("placed") or {}).get("sets") or 1) > 1


def _try(row: dict) -> object:
    """The try he was placed for: a throw's own row has no "try"."""
    return (row.get("placed") or {}).get("try")


def checks(reps: list[dict], staged: str) -> list[tuple[str, bool]]:
    """`reps`: every row of the self-test, in order; `staged`: how the label of the copy with the fault ends."""
    tests = [r["reads"] for r in reps if r.get("event") == TEST]
    reads = tests[0] if tests else []
    bad = faults(reps)
    after = [next((r for r in reps[reps.index(b) + 1:] if "landed" in r and r.get("label") == b.get("label")), None) for b in bad]
    shown = [r for r in reps if "landed" in r and r.get("how") != "stuck" and exact(r)]
    return [("set to 30, 45, 60 and 75 degrees up, the view read back and the change sent are within 0.3 and the body has no pitch",
             [r[0] for r in reads[:-1]] == PITCHES and all(map(upright, reads[:-1]))),
            ("the old teleport tilts the body with the view (the check sees the fault it is for)",
             bool(reads) and _near(reads[-1][2], reads[-1][0], BODY_DEG)),
            ("every exact-angles throw left from a view that held, the body upright", bool(shown) and all(held(r.get("placed")) for r in shown)),
            ("the staged view that never held was set 3 times and its throw was none: one view_fault row, no landed, then the same "
             "spot thrown on the same try",
             len(bad) == 1 and str(bad[0].get("label")).endswith(staged) and "landed" not in bad[0] and (bad[0].get("placed") or {}).get("sets") == SETS
             and after[0] is not None and _try(after[0]) == bad[0].get("try") is not None
             and after[0].get("level") == bad[0].get("level") and held(after[0].get("placed")))]
