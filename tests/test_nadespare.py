"""A lineups session that runs out of spots fills its block: spares, then a blind lap (coach.nadespare,
NadeDrill Spare.cs, review 1797711069)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import nadefresh, nadeplan, nadespare


def lineup(i: int, **k: object) -> dict:
    return {"label": f"L{i}", "nade": "flashbang", "source": "book", "side": "CT", "land": [i * 1000.0, 0.0, 0.0],
            "radius": 90, "how": "throw", "move": "standing", "pos": [0.0, 0.0, 0.0], "ang": [0.0, 0.0]} | k


BOOK = [lineup(i) for i in range(20)] + [lineup(20, how="jumpthrow")]   # a first session takes 12 new
SMOKE = lineup(11, nade="smokegrenade")   # another kind: left out with `only`


def test_spares_are_the_next_new_of_the_technique() -> None:
    pick = nadeplan.plan(BOOK[:4], [])
    got = nadespare.spares(BOOK, [], pick)
    assert [x["label"] for x in got] == ["L4", "L5", "L6", "L7"]
    assert all(x["plan"] == "spare" and "target_suspect" in x for x in got)
    assert [x["label"] for x in nadespare.spares(BOOK[:6], [], pick)] == ["L4", "L5"]
    rows = [{"label": "L4", "t": 1.0, "landed": True}]   # thrown before: under way, no spare
    assert "L4" not in [x["label"] for x in nadespare.spares(BOOK, rows, pick)]


def test_spares_need_no_taught_or_moving_check() -> None:
    """The plugin runs Taught.Check and DropMoving on the session's spots at load, not on the spares
    it appends later. Neither is needed: a spare was never thrown, so it is "learn" (Taught.Check only
    sends a spot past "learn" back), and the spot file it comes from is teachable only
    (nadefresh.stale rewrites it otherwise), so none is on the move."""
    from coach import nadedrill
    got = nadespare.spares(BOOK, [], nadeplan.plan(BOOK[:4], []))
    assert got and all(x["stage"] == "learn" and nadedrill.teachable(x) for x in got)


def test_session_has_spares_and_fill(tmp_path: Path) -> None:
    (tmp_path / "nades_de_dust2.json").write_text(json.dumps([SMOKE, *BOOK]))
    with mock.patch.object(nadeplan, "past_rows", lambda mp: []), mock.patch.object(nadefresh, "stale", lambda mp, f=None: False):
        body = nadefresh.session("de_dust2", folder=tmp_path, only=("flashbang",))
        staged = nadefresh.session("de_dust2", folder=tmp_path, every=True, fill_laps=1)
        plain = nadefresh.session("de_dust2", folder=tmp_path, every=True)
    assert body["fill"] and body["plan"]["spares"] == len(body["spares"]) == 4
    assert not {x["label"] for x in body["spares"]} & {x["label"] for x in body["spots"]}
    assert "L20" not in {x["label"] for x in body["spares"] + body["spots"]}   # a locked technique
    assert all(x["nade"] == "flashbang" for x in body["spares"])
    assert staged["fill"] and staged["fill_laps"] == 1 and staged["spares"] == []
    assert "fill" not in plain


def rep(label: str, **k: object) -> dict:
    return {"label": label, "landed": True, "first": False, "view": "blind", "retest": True, "retest_why": "lap"} | k


def test_checks() -> None:
    before = [{"label": "A", "landed": True, "passed": True}, {"label": "B", "landed": False, "passed": False}]
    good = before + [{"event": "lap", "n": 1}, rep("A"), {"event": "complete"}]
    assert all(ok for _, ok in nadespare.checks(good)[:2])
    assert not nadespare.checks(before + [{"event": "complete"}])[0][1]   # no lap
    assert not nadespare.checks(before + [{"event": "lap", "n": 1}, rep("A", retest_why="landed_with_marks")])[0][1]
    assert not nadespare.checks(before + [{"event": "lap", "n": 1}, rep("B")])[0][1]


def test_only_the_lap_reps_say_lap() -> None:
    """A plain retest queued after the first lap keeps its own why (16ccd34 labelled it "lap")."""
    lap = [{"event": "lap", "n": 1}, rep("A")]
    plain = rep("B", retest_why="landed_with_marks")
    assert nadespare.lap_only(lap + [plain, {"event": "lap", "n": 1}, rep("A")])
    assert nadespare.lap_only([plain, *lap])
    assert not nadespare.lap_only(lap + [rep("B")])   # a second "lap" row in a lap of 1
    assert not nadespare.lap_only([rep("B"), *lap])   # a "lap" before any lap began
    assert not nadespare.lap_only([rep("A")])
    assert nadespare.lap_only([])
    done = [{"label": "A", "landed": True, "passed": True}, *lap]
    assert all(ok for _, ok in nadespare.checks(done)[:2])
    assert not nadespare.checks([rep("B"), *done])[0][1]   # a "lap" row before the lap
