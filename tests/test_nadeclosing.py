"""A passed lineup's blind retest counts, the session's end is for those (coach.nadeclosing, NadeDrill
Closing.cs, review 1798457114): on that session's own rows, 73 throws at 8 new smokes."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import test_session_learning

from coach import gui_data, nadeclosing, nadedrill, nadeplan, serverdrills, weekhours

ROOT = Path(__file__).resolve().parent
_F = json.loads((ROOT / "fixtures/nade_1798457114.json").read_text())
PLAYED = [dict(zip(_F["fields"], r, strict=True)) for r in _F["rows"]]


def counted(rows: list[dict]) -> list[dict]:
    """The rows as the plugin writes them now."""
    at = nadeclosing.due(rows)
    return [r | {"first": True, "retest": False, "promoted": True} if i in at else r for i, r in enumerate(rows)]


class SessionTest(test_session_learning.LearningTest):
    """0ae5993's own tests, and its session with the retests counted."""

    def test_the_session_has_a_score_now(self) -> None:
        log = nadedrill.score(counted(PLAYED))
        assert (log["landed_of_5"], log["tests"], log["tests_landed"], log["countable"]) == (2, 3, 2, False)
        assert self.finish(counted(PLAYED))["logged"] == 2
        [s] = gui_data.load_tracker()["sessions"]
        assert s["value"] == 2 and not weekhours.gated(s)   # 3 tests of the 5 the gate needs

    def test_with_no_counted_retest_it_ends_as_before(self) -> None:
        log = nadedrill.score(PLAYED)
        assert (log["landed_of_5"], log["tests"], log["countable"]) == (None, 0, False)
        assert self.finish(PLAYED)["logged"] == 0
        [s] = gui_data.load_tracker()["sessions"]
        assert s["value"] == 0 and not weekhours.gated(s)


def test_the_three_retests_count_a_comeback_does_not() -> None:
    got = [(PLAYED[i]["label"].split(" Smoke")[0], PLAYED[i]["landed"]) for i in nadeclosing.due(PLAYED)]
    assert got == [("T A Long", True), ("T Arch", True), ("CT B Cut Off", False)]
    ready = {"event": "ready"}   # a row that is no throw is none between, and keeps the others' places
    assert nadeclosing.due([ready, *PLAYED]) == [i + 1 for i in nadeclosing.due(PLAYED)]
    near = [r | {"label": "x"} if r["label"].startswith("T Cart") else r for r in PLAYED[:24]]
    assert nadeclosing.due([r for r in near if r["label"] != "x"]) == []   # Arch alone was between


def test_a_new_lineup_with_passed_ones_waiting() -> None:
    end = [r | {"closing": r["t"] >= 960} for r in PLAYED]   # 19 minutes: the last 180 s
    [i] = nadeclosing.waiting(end)
    assert end[i]["label"].startswith("CT Half Wall")   # Moto and Banana had passed
    assert nadeclosing.waiting(PLAYED) == []


def rep(label: str, left: int, **k: object) -> dict:
    return {"label": label, "landed": True, "level": "blind", "stage": "aim", "view": "blind", "left_s": left, "closing": left <= 180} | k


def test_checks() -> None:
    marks = {"level": "hints"}
    back = {"level": "retest", "retest_why": nadeclosing.WHY, "others": 2}
    up = {"first": True, "promoted": True}
    ladder = [rep("A", 400, **marks), rep("A", 390, **marks), rep("A", 380, passed=True)]
    good = [*ladder, rep("B", 300, **marks), rep("B", 290, **marks), rep("C", 280), rep("A", 270, **back, **up),
            rep("B", 200, passed=True), rep("B", 170, **back | {"others": 0}, retest=True), rep("D", 160), {"event": "lap"}]
    assert [ok for _, ok in nadeclosing.checks(good)] == [True] * 3
    assert [ok for _, ok in nadeclosing.checks(ladder)] == [False] * 3
    early = [r for r in good if r.get("others") != 0]   # B's retest never came before D
    assert [ok for _, ok in nadeclosing.checks(early)] == [True, False, True]
    assert not nadeclosing.checks([*good, rep("E", 1140)])[2][1]   # the clock started again
    void = [*good[:5], rep("C", 280, learn_void=True), rep("A", 270, **back, **up)]
    assert not nadeclosing.checks(void)[0][1]   # a void throw is none between


def test_the_self_test_has_them() -> None:
    assert nadeclosing.checks([]) == serverdrills.DRILLS["nades"].selftest.checks([])[-3:]   # type: ignore[union-attr]


def test_the_plugin_has_the_same_numbers() -> None:
    cs = (ROOT.parent / "plugins/NadeDrill/Closing.cs").read_text()
    assert re.findall(r"const \w+ (?:Others|CloseS) = (\d+)", cs) == [str(nadeclosing.OTHERS), str(nadeclosing.CLOSE_S)]


@pytest.mark.parametrize(("under_way", "new"), [(False, nadeplan.FIRST_NEW), (True, nadeplan.NEW_SPOTS)])
def test_a_maps_first_session_takes_six_new(under_way: bool, new: int) -> None:
    from test_nadespare import BOOK
    rows = [{"label": "L4", "t": 1.0, "landed": True}] if under_way else []
    assert sum(x["plan"] == "new" for x in nadeplan.plan(BOOK, rows)) == new
