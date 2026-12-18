"""coach.utilreact: the bots of a flash spot he has down react."""
from __future__ import annotations

import json
from pathlib import Path

from coach import utildrill as U
from coach import utilreact as R

BOT = {"start": [-40.0, 12.0], "saw": [0.9, None], "turned": [True, False], "away": [170.0, 5.0]}


def past(label: str, *useful: bool, match: float = 3.0, **kw) -> list[dict]:
    return [{"label": label, "match": match, "hit": 1.0, "useful": u} | kw for u in useful]


def test_run_counts_his_useful_throws_in_a_row_up_to_the_last() -> None:
    rows = (past("Shop", True, False, True, True, True) + past("Shop", False, shown=True)   # F8's: not counted
            + past("Palace", True, True, False) + past("Shop", True, match=1.0)            # another spot of that label
            + [{"label": "Shop", "match": 3.0, "hit": 0.0}])                               # no "useful": an old row
    spots = [{"label": "Shop", "match": 3.0}, {"label": "Palace", "match": 3.0}, {"label": "Apps", "match": 3.0}]
    assert [s["run"] for s in R.run(spots, rows)] == [3, 0, 0]


def test_reacts_on_a_flash_from_the_run() -> None:
    assert R.reacts("flashbang", 3) and R.reacts("flashbang", 5)
    assert not R.reacts("flashbang", 2) and not R.reacts("hegrenade", 4) and not R.reacts("flashbang", None)


def test_session_writes_each_spots_run(tmp_path: Path) -> None:
    spots = [{"side": "T", "label": "Shop", "match": 4.8, "nade": "flashbang"}]
    U.spot_file("de_mirage", tmp_path).write_text(json.dumps(spots))
    s = U.session("de_mirage", tmp_path, past=past("Shop", True, True, True, match=4.8))
    assert s["spots"][0]["run"] == 3


def test_seed_makes_the_first_flash_react() -> None:
    spots = [{"label": "HE", "match": 30.0, "nade": "hegrenade"}, {"label": "Shop", "match": 4.8, "nade": "flashbang"}]
    seeded = R.run(spots, R.seed(spots))
    assert [s["run"] for s in seeded] == [0, R.REACT_RUN]
    assert R.seed(spots[:1]) == []


def row(spot: int, run: int, useful: bool, react: dict | None = None, nade: str = "flashbang", **kw) -> dict:
    return {"spot": spot, "run": run, "useful": useful, "react": react, "nade": nade} | kw


def test_runs_ok() -> None:
    ok = [row(1, 3, True, BOT), row(2, 0, True), row(1, 4, False, BOT, shown=True), row(1, 4, False, BOT), row(1, 0, True)]
    assert R.runs_ok(ok)
    assert not R.runs_ok([row(1, 3, True), row(1, 3, True)])     # no step up after a useful one
    assert not R.runs_ok([row(1, 3, False), row(1, 1, True)])    # not back to 0 after a wasted one
    assert not R.runs_ok([{"spot": 1, "useful": True}])         # an old row: no run


def test_bots_ok() -> None:
    assert R.bots_ok(BOT)
    assert R.bots_ok(BOT | {"saw": [0.21, 0.1], "turned": [False, False]})       # within a tick of the turn, or too late
    assert not R.bots_ok(BOT | {"start": [-61.0, 0.0]})                          # turned more than 60 at the start
    assert not R.bots_ok(BOT | {"saw": [0.9, 0.5]})                              # saw it in time, never turned
    assert not R.bots_ok(BOT | {"saw": [None, None]})                            # turned from what it never saw
    assert not R.bots_ok(BOT | {"away": [60.0, 5.0]})                            # turned, still looking at it
    assert not R.bots_ok(BOT | {"away": [170.0]})                                # one value short
    assert not R.bots_ok({"start": []} | {k: [] for k in ("saw", "turned", "away")})
    assert not R.bots_ok({"start": [1.0]})


def test_checks() -> None:
    good = [row(1, 3, True, BOT), row(1, 4, False, BOT), row(1, 0, True), row(2, 5, True, None, "hegrenade")]
    assert all(ok for _, ok in R.checks(good))
    assert not any(ok for _, ok in R.checks([]))
    named = dict(R.checks([row(1, 3, True, None), row(1, 4, True, BOT | {"turned": [False, False]})]))
    assert not named["the bots reacted exactly at a flash spot useful 3 times in a row"]
    assert not named["a reacting bot turned from a flash it saw, only then"]
    assert all(n in dict(U.test_checks([])) for n in named)


def test_score() -> None:
    assert R.score([row(1, 3, True, BOT), row(1, 4, False, BOT), row(1, 0, True)]) == {"react_throws": 2, "react_useful": 1}
    assert U.score([])["react_throws"] == 0
