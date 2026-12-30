"""coach.nadewrongaim: the lineups self-test's mixed-up lineup caught by his aim (WrongAim.cs)."""
from __future__ import annotations

from coach import nadecomeback
from coach import nadewrongaim as W

FIRST = {"label": "A", "land": [1.0, 2.0, 3.0], "ang": [-20.0, 170.0], "set": {"from": "x"}, "stage": "call"}
UP, WITH = "A" + W.UP, "A" + W.WITH


def turn(label: str, **k: object) -> dict:
    return {"label": label, "retest": True, "first": False, "view": "blind", "landed": True, "retest_why": W.WHY} | k


def rows(**k: object) -> list[dict]:
    first = {"label": UP, "first": True, "result": "wrong_lineup", "wrong_lineup": WITH, "wrong_by": "aim", "landed": False} | k
    return [{"label": WITH, "landed": True}, first, turn(UP), turn(WITH), turn(WITH), turn(UP), {"label": "B", "landed": True}]


def test_stage() -> None:
    other, up = W.stage([FIRST, {"label": "B"}])
    assert other == {"label": WITH, "land": FIRST["land"], "ang": FIRST["ang"], "stage": "aim"}
    assert up["ang"] == FIRST["ang"] and up["tries"] == 1 and up["set"]["siblings"] == [
        {"label": WITH, "call": "MIXED WITH", "land": FIRST["land"], "ang": [-20.0, -170.0]}]   # yaw wrapped
    assert W.stage([]) == [] and "set" in FIRST


def test_checks() -> None:
    assert [ok for _, ok in W.checks(rows())] == [True, True]
    assert [ok for _, ok in W.checks([])] == [False, False]
    assert not W.checks(rows(wrong_by="burst"))[0][1] and not W.checks(rows(result="missed"))[0][1]
    assert not W.checks(rows(wrong_lineup="B"))[0][1]
    good = rows()
    for bad in (good[:5], [*good, turn(UP)], [*good[:2], good[2], good[3], good[5], good[4], *good[6:]], [*good[:5], turn(UP, landed=False)],
                [*good[:5], turn(UP, view="call")], [*good[:2], {"label": "B"}, *good[2:]]):
        assert not W.checks(bad)[1][1]


def test_a_turn_never_had_to_wait() -> None:
    """The pair's turns come at once; a plain retest that soon had to wait."""
    reps = [{"label": UP, "landed": False, "t": 100.0}, turn(UP, t=101.0)]
    assert not nadecomeback.due_wait(reps, 1)
    assert nadecomeback.due_wait([reps[0], turn(UP, t=101.0, retest_why="landed_with_marks")], 1)
