"""A spot landed twice with the marks is retested blind later in the session (NadeDrill Retest.cs,
review 1797596074): its rows count toward no score and no stage, the review counts them apart."""
from __future__ import annotations

from coach import nadeplan, naderetest, nadereview, nadescore
from coach import nadedrill as nd


def row(spot: int, label: str, view: str, landed: bool, first: bool = False, **k: object) -> dict:
    return {"t": 100.0 + spot, "spot": spot, "label": label, "stage": "aim", "first": first, "view": view,
            "level": view, "landed": landed, "result": "landed" if landed else "missed", "passed": False} | k


def retest(spot: int, label: str, landed: bool, **k: object) -> dict:
    return row(spot, label, "blind", landed, level="retest", retest=True) | k


A = [row(1, "A", "blind", False, True), row(1, "A", "hints", True), row(1, "A", "hints", True)]
B, C = [row(2, "B", "blind", True, True)], [row(3, "C", "blind", True, True)]


def test_checks_a_spaced_retest() -> None:
    good = A + B + C + [retest(1, "A", True)]
    assert all(ok for _, ok in naderetest.checks(good))
    assert not any(ok for _, ok in naderetest.checks(A + B + C))   # none
    assert not naderetest.checks(A + B + [retest(1, "A", True)] + C)[0][1]   # one spot later only
    assert naderetest.checks(A + B + [retest(1, "A", True, wait_s=12.0)])[0][1]   # no other spot left: waited
    assert naderetest.checks(A + B + [retest(1, "A", True, t=131.0)])[0][1]   # or overdue by then
    assert not naderetest.checks(B + C + [retest(1, "A", True)])[0][1]   # no row of its own before
    assert not naderetest.checks(A + B + C + [retest(1, "A", True, first=True)])[0][1]
    assert not naderetest.checks(A + B + C + [retest(1, "A", True, passed=True)])[0][1]


def test_scored_apart() -> None:
    rows = A + B + C + [retest(1, "A", True), retest(2, "B", False)]
    got = nd.score(rows)
    assert got["retests"] == "1/2" and got["tried"] == 3 and got["landed_of_5"] == 2
    assert nd.score(A + B)["retests"] is None
    assert nadescore.retests([retest(1, "A", True, shown=True)]) is None   # F8 on a retest: not one
    rev = nadereview.throws(rows)
    assert rev["retests"] == "1/2" and rev["blind_first_throws"] == 3


def test_retest_moves_no_stage() -> None:
    learn = [row(1, "A", "hints", True, stage="learn"), retest(1, "A", True, stage="learn")]
    assert nadeplan.stage(learn) == ("learn", 1)   # the retest's land is not the 2nd learn land
    aim = [row(1, "A", "hints", True, stage="learn")] * 2 + [retest(1, "A", True, first=True)]
    assert nadeplan.stage(aim) == ("aim", 0)
