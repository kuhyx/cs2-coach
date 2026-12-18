"""coach.utilrepeat: his last useful throw at a spot, shown to repeat."""
from __future__ import annotations

import json
from pathlib import Path

from coach import utildrill as U
from coach import utilreact
from coach import utilrepeat as R


def rel(x: float = 1.0, pos: bool = True) -> dict:
    return {"speed": 0.0, "air": True, "duck": False, "pitch": -5.0, "yaw": 90.0} | ({"pos": [x, 2.0, 3.0]} if pos else {})


def past(label: str, useful: bool, release: dict | None, match: float = 3.0, **kw) -> dict:
    return {"label": label, "match": match, "useful": useful, "release": release} | kw


def test_best_is_his_last_useful_not_shown_throw_with_a_place() -> None:
    rows = [past("Shop", True, rel(1.0)), past("Shop", True, rel(2.0)), past("Shop", False, rel(3.0)),   # a wasted one leaves it
            past("Shop", True, rel(4.0), shown=True),            # F8's: not his
            past("Shop", True, rel(5.0, pos=False)),             # an old row: no place
            past("Shop", True, rel(6.0), match=1.0),             # another spot of that label
            past("Palace", True, None)]
    spots = [{"label": "Shop", "match": 3.0}, {"label": "Palace", "match": 3.0}]
    assert [s["best"] for s in R.best(spots, rows)] == [rel(2.0), None]


def test_session_gives_each_spot_its_best(tmp_path: Path) -> None:
    U.spot_file("de_mirage", tmp_path).write_text(json.dumps([{"side": "T", "label": "Shop", "match": 4.8, "nade": "flashbang"}]))
    s = U.session("de_mirage", tmp_path, past=[past("Shop", True, rel(), match=4.8, hit=5.0)])
    assert s["spots"][0]["best"] == rel()


def test_seed_gives_the_react_spot_a_best_at_its_own_place() -> None:
    spots = [{"label": "HE", "match": 30.0, "nade": "hegrenade", "pos": [9.0, 9.0, 9.0], "ang": [0.0, 0.0]},
             {"label": "Shop", "match": 4.8, "nade": "flashbang", "pos": [1.0, 2.0, 3.0], "ang": [-10.0, 45.0]}]
    rows = R.seed(utilreact.seed(spots), spots)
    assert len(rows) == utilreact.REACT_RUN
    assert [s["best"] for s in R.best(spots, rows)] == [
        None, {"speed": 0.0, "air": False, "duck": False, "pitch": -10.0, "yaw": 45.0, "pos": [1.0, 2.0, 3.0]}]


def rep(spot: int, try_: int, useful: bool, shown: bool = False) -> dict:
    return {"spot": spot, "try": try_, "useful": useful, "shown": shown}


def test_score_counts_try_2_after_a_useful_try_1() -> None:
    reps = [rep(1, 1, True), rep(1, 2, True),       # repeated
            rep(2, 1, True), rep(2, 2, False),      # not
            rep(3, 1, False), rep(3, 2, True),      # after a wasted one: not counted
            rep(4, 1, True, shown=True), rep(4, 2, True), rep(5, 1, True), rep(5, 2, True, shown=True),  # F8
            rep(6, 1, True), rep(7, 2, True)]       # another spot
    assert R.score(reps) == {"repeat_tries": 2, "repeat_useful": 1, "repeat_pct": 50.0}
    assert U.score([])["repeat_pct"] is None


OFF = {"u": 12, "dyaw": 1.5, "dpitch": -0.4}


def row(spot: int, useful: bool, repeat: bool, run: int = 0, **kw) -> dict:
    return {"spot": spot, "useful": useful, "repeat": repeat, "run": run, "release": rel(), "release_t": 98.0,
            "t": 100.0} | ({"rel_off": OFF} if repeat else {}) | kw


def test_checks() -> None:
    good = [row(1, True, True, run=3), row(2, False, False), row(2, True, False, shown=True), row(2, True, False),
            row(2, False, True), row(1, False, True)]
    assert all(ok for _, ok in R.checks(good))
    assert not any(ok for _, ok in R.checks([]))
    named = R.checks([row(1, True, False), row(1, True, True) | {"release": rel(pos=False)}])
    assert [ok for _, ok in named] == [False, True]
    assert all(n in dict(U.test_checks([])) for n, _ in named)
    for bad in ([row(1, True, False, run=3)],                          # seeded, not shown
                [row(1, True, False), row(1, True, False)],            # useful, then not shown
                [row(1, True, True)],                                  # shown before any useful throw
                [row(1, True, True, run=1) | {"rel_off": {"u": 1}}],   # how far off, short
                [row(1, True, True, run=1, release_t=101.0)],          # a release after its burst
                [row(1, True, True, run=1, release_t=None)]):          # none
        assert not all(ok for _, ok in R.checks(bad))
