"""coach.nadewrongcall: the lineups self-test's wrong lineup caught by where it burst (WrongCall.cs)."""
from __future__ import annotations

from coach import nadepromote, nadespare
from coach import nadewrongcall as W

FIRST = {"label": "A", "land": [1.0, 2.0, 3.0], "set": {"from": "x"}, "stage": "call"}
CALL = "A" + W.CALL


def wrong(**k: object) -> dict:
    return {"label": CALL, "first": True, "retest": False, "result": "wrong_lineup", "wrong_lineup": "A",
            "why": "you threw A, 3 off", "landed": False} | k


def pair(label: str, **k: object) -> dict:
    return {"label": label, "pair_call": True, "view": "call", "landed": True} | k


def test_stage_is_the_first_on_another_target_in_no_set() -> None:
    got = W.stage(FIRST)
    assert got == {"label": CALL, "land": [1.0, 2.0 + W.OFF, 3.0], "stage": "aim"}
    assert FIRST["land"] == [1.0, 2.0, 3.0] and "set" in FIRST   # the first untouched


def test_checks() -> None:
    good = [wrong(), {"label": "B", "landed": True}, pair(CALL), pair("A"), {"label": "B", "landed": True}]
    assert all(ok for _, ok in W.checks(good)[:2])   # the rest: tests/test_nadewrongaim.py
    ok = lambda rows, i: W.checks(rows)[i][1]   # noqa: E731
    assert not ok([], 0) and not ok([], 1)
    assert not ok([wrong(result="missed"), *good[1:]], 0)
    assert not ok([wrong(wrong_lineup="B"), *good[1:]], 0)
    assert not ok([wrong(why="1895 u off"), *good[1:]], 0)
    assert ok([wrong(retest=True), wrong()], 0)   # a retest's is no first throw
    assert not ok([wrong(), pair(CALL), {"label": "B"}, pair("A")], 1)   # not one after the other
    assert not ok([wrong(), pair(CALL), pair("B")], 1)   # not the wrong call's two
    assert not ok([wrong(), pair(CALL, view="blind"), pair("A", view="blind")], 1)
    assert not ok([*good, pair("B", view="blind")], 1)   # a pair rep not served as a call
    assert not ok([wrong(), pair("A"), pair(CALL)], 1)   # the called one first


def test_spare_and_promote_checks_take_the_pair() -> None:
    before = [{"label": "A", "landed": True, "passed": True, "stage": "learn"}, {"label": CALL, "landed": False, "passed": False}]
    rep = {"first": False, "retest": True, "retest_why": "lap"}
    lap = [{"event": "lap", "n": 2}, pair(CALL, **rep), pair("A", **rep), {"event": "complete"}]
    assert nadespare.checks(before + lap)[0][1]
    assert not nadespare.checks(before + [lap[0], pair(CALL, **rep, view="blind"), *lap[2:]])[0][1]
    up = pair("A", first=True, retest=False, promoted=True, shown=False, passed=False, level="retest", retest_why="lap", stage="aim")
    assert nadepromote.counted(up) and not nadepromote.counted({**up, "pair_call": False})
    assert nadespare.checks(before + [lap[0], pair(CALL, **rep), up, lap[-1]])[0][1]
