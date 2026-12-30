"""The lineups drill's self-test of a mixed-up lineup caught by his aim (the plugin's WrongAim.cs;
review 1798458821: on CT Spawn From Xbox he twice aimed at the waterfall lineup's angles, 3.0 to 3.1°
higher and 4.1 to 4.2° left, but with CT Spawn's left click it burst about 230 u from the waterfall's
target, so no row said "wrong_lineup").

coach.nadetest stages two copies of the first spot last, at "aim", on its own target: WITH, thrown
exact, and UP, one try, in a set with WITH, whose declared angles are OFF degrees to the side. UP's
first throw goes OFF degrees off: it bursts near no lineup, but its aim is WITH's, so it is a
"wrong_lineup" by "aim". The two then take turns, blind, "retest_why" WHY, in the order UP, WITH, WITH,
UP (the called one, the thrown one twice, the called one: swapping every time is no answer; review
1798456040), until each has landed twice in a row: four throws, all exact.
"""
from __future__ import annotations

UP, WITH = " (mixed up)", " (mixed up with)"   # the copies' labels end so (WrongAim.cs Test)
OFF = 20.0           # the plugin's TestOffDeg
WHY = "wrong_call"   # the turns' "retest_why" (Tally.MixWhy)


def stage(ss: list[dict]) -> list[dict]:
    """[WITH, UP], copies of the first of `ss` (none without one)."""
    if not ss:
        return []
    base = {k: v for k, v in ss[0].items() if k != "set"} | {"stage": "aim"}
    pitch, yaw = base["ang"]
    other = {**base, "label": base["label"] + WITH}
    sib = {"label": other["label"], "call": "MIXED WITH", "land": other["land"], "ang": [pitch, (yaw + OFF + 540) % 360 - 180]}
    return [other, {**base, "label": base["label"] + UP, "tries": 1, "set": {"from": "the test", "call": "MIXED UP", "siblings": [sib]}}]


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """`reps`: the self-test's throw rows, in order."""
    at = next((i for i, r in enumerate(reps) if str(r.get("label")).endswith(UP)), None)
    first = reps[at] if at is not None else {}
    up, other = str(first.get("label")), str(first.get("wrong_lineup"))
    turns = [i for i, r in enumerate(reps) if r.get("retest_why") == WHY]
    return [("a blind throw aimed at a sibling's angles that burst on no lineup was a wrong_lineup by its aim",
             first.get("result") == "wrong_lineup" and first.get("wrong_by") == "aim" and other == up.removesuffix(UP) + WITH),
            ("a mixed-up lineup and the one he aimed at were thrown blind in the order called, thrown, thrown, called",
             at is not None and turns == list(range(at + 1, at + 5)) and [reps[i].get("label") for i in turns] == [up, other, other, up]
             and all(reps[i].get("view") == "blind" and reps[i].get("retest") and not reps[i].get("first") and reps[i].get("landed")
                     for i in turns))]
