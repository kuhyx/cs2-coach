"""coach.dmstep (review 1797531901, idea 2): a moving target per DM map that steps down from his
last session, on the strip from his first spawn, in the review line and toward counter_hard."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import dmconsole, dmdrill, dmhint, dmlives, dmrule, dmstep, history
from tests.test_dmmaps import TWO, judge


def m(mv: float | None, shots: int = 100, mins: float = 10.0) -> dict:
    return {"min": mins, "first_shots": shots, "moving_pct": mv}


def test_last_sessions_moving_share() -> None:
    a = {"started": 100}
    past = [{"drill": "dm", "started": 10, "evidence": {"rules": {"moving_pct": 30.5, "first_shots": 50}}},
            {"drill": "dm", "started": 20, "evidence": {"rules": {
                "first_shots": 60, "checks": [{"what": dmrule.MOVING_CHECK, "value": 41.0}]}}},
            {"drill": "dm", "started": 30}, {"drill": "strafe", "started": 40, "evidence": {"rules": {"moving_pct": 1.0}}},
            {"drill": "dm", "started": 200, "evidence": {"rules": {"moving_pct": 2.0}}}]
    assert dmstep.last(a, past) == 35.75  # the two before it that measured them, any end
    assert dmstep.last(a, past[:1]) == 30.5
    assert dmstep.last(a, past[2:]) is None


def test_the_median_of_the_last_three_sets_the_first_target() -> None:
    def dm_(started: int, mv: float) -> dict:
        return {"drill": "dm", "started": started,
                "evidence": {"rules": {"moving_pct": mv, "first_shots": 90}}}
    past = [dm_(10, 2.0), dm_(20, 34.5), dm_(30, 34.0), dm_(40, 14.3)]
    a = {"started": 100}
    assert dmstep.last(a, past) == 34.0  # one short good run does not set it; the 4th back is out
    maps = [m(34.4)]
    dmstep.mark(maps, dmstep.last(a, past), False)
    assert maps[0]["target"] == dmstep.CAP


def test_a_short_partial_does_not_move_the_ladder() -> None:
    def dm_(started: int, mv: float, shots: int | None) -> dict:
        rules = {"moving_pct": mv} | ({} if shots is None else {"first_shots": shots})
        return {"drill": "dm", "started": started, "evidence": {"verified": False, "rules": rules}}
    past = [dm_(10, 35.1, 168), dm_(20, 3.7, dmrule.MIN_FIRST_SHOTS - 1), dm_(30, 0.0, None)]
    assert dmstep.last({"started": 100}, past) == 35.1  # the one before, unverified too
    assert dmstep.last({"started": 100}, past[1:]) is None


def test_each_map_steps_down_from_the_last() -> None:
    maps = [m(31.0), m(24.0), m(12.0), m(None), m(30.0, shots=19), m(9.0, mins=0.5), m(25.4), m(30.0)]
    dmstep.mark(maps, 34.2, False)
    assert [x["target"] for x in maps] == [25, 25, 19, 15, 15, 15, 15, 20]  # never over 25: 34 - 5, then 31 - 5
    assert [x["step_kept"] for x in maps] == [False, True, True, None, None, None, False, False]
    first = [m(16.0)]
    dmstep.mark(first, 18.0, False)  # never under the session's 15 %
    assert (first[0]["target"], first[0]["step_kept"]) == (15, False)
    dmstep.mark(first, None, False)  # no session before: the cap
    assert (first[0]["target"], first[0]["step_kept"]) == (25, True)
    dmstep.mark(first, None, True)  # an offline game: nothing judged
    assert first[0]["step_kept"] is None
    edge = [m(25.5), m(24.5)]  # kept as the strip rounds it
    dmstep.mark(edge, None, False)
    assert [x["step_kept"] for x in edge] == [False, False] and edge[1]["target"] == 21


def test_a_bad_map_does_not_loosen_the_next_target() -> None:
    maps = [m(39.0), m(34.0), m(23.0)]  # review 1798639088: 34 % was his normal level
    dmstep.mark(maps, 23.0, False)
    assert [(x["target"], x["step_kept"]) for x in maps] == [(18, False), (25, False), (25, True)]


def half(shots: int, mv: float | None, counter: float | None) -> dict:
    return {"first_shots": shots, "moving_pct": mv, "counter_of_moving_stops_pct": counter}


def test_the_rest_of_the_map_must_hold_the_target_too() -> None:
    def kept(*halves: dict) -> bool | None:
        maps = [m(22.0) | ({"halves": list(halves)} if halves else {}), m(30.0)]
        dmstep.mark(maps, None, False)
        assert maps[1]["target"] == 17  # steps from the whole map, held or not
        return maps[0]["step_kept"]
    first_part = half(50, 14.0, 52.0)
    assert kept(first_part, half(43, 28.0, 19.0)) is False  # over 25 after the first 5 minutes
    assert kept(first_part, half(20, 25.4, 19.0)) is True  # as the strip rounds it
    assert kept(first_part, half(19, 90.0, 0.0)) is True  # too few first shots: judged as before
    assert kept() is True  # no halves (a short map, an old session)
    over = [m(30.0) | {"halves": [first_part, half(30, 5.0, 60.0)]}]
    dmstep.mark(over, None, False)
    assert over[0]["step_kept"] is False  # a good rest does not save the whole map
    local = [m(22.0) | {"halves": [first_part, half(43, 28.0, 19.0)]}]
    dmstep.mark(local, None, True)
    assert local[0]["step_kept"] is None


def test_both_halves_on_his_console() -> None:
    def full(shots: int, mv: float | None, counter: float | None) -> dict:
        return half(shots, mv, counter) | {"s": 300, "kills": 9, "deaths": 7, "hs_pct": 33, "life_s": 14.0}
    two = [full(47, 14.9, 52.0), full(43, 27.9, 19.0)]
    maps = [m(3.0, mins=0.5), m(22.8) | {"target": 25, "step_kept": False, "halves": two},
            m(20.0) | {"target": 18, "step_kept": None, "halves": two}, m(20.0, mins=2.0)]
    said = f"halves {dmlives.text(two)}"

    def console(ev: dict) -> list[str]:
        for _ in range(2):  # each tick: said once
            dmstep.console({"started": 1}, ev)
        lines = dmconsole.LOG.read_text().splitlines() if dmconsole.LOG.exists() else []
        return [x[9:] for x in lines]
    assert console({}) == console({"rules": {"maps": maps[:2]}}) == []  # still on that map
    assert console({"rules": {"maps": maps[:3]}}) == [f"Map 1 {said} · step ≤ 25 % missed"]
    assert console({"menu": True, "rules": {"maps": maps}})[1:] == [f"Map 2 {said}"]
    last = [m(22.8) | {"target": 25, "step_kept": True, "halves": two}]
    assert console({"verified": True, "rules": {"maps": last}})[-1].endswith("· step ≤ 25 % kept")


def test_a_map_of_five_minutes_has_no_step_on_its_halves() -> None:
    bad = [half(50, 14.0, 52.0), half(43, 28.0, 19.0)]
    maps = [m(22.0, mins=5.0) | {"halves": bad}, m(22.0, mins=5.1) | {"halves": bad}]
    dmstep.mark(maps, None, False)
    assert [x["step_kept"] for x in maps] == [True, False]


def test_the_strip_line() -> None:
    maps = [m(31.0) | {"target": 25}, m(0.0, mins=0.2) | {"target": 26}, m(28.0, shots=9) | {"target": 26}]
    assert dmstep.live({"rule": "tap", "maps": maps}) == "Map 2 target: ≤ 26 % moving"  # no "now" before 10
    maps[-1]["first_shots"] = 10
    assert dmstep.live({"rule": "tap", "maps": maps}) == "Map 2 target: ≤ 26 % moving · now 28 %"
    assert dmstep.live({"rule": "tap", "maps": maps[:1]}) == "Map 1 target: ≤ 25 % moving · now 31 %"
    assert dmstep.live({"rule": "tap", "maps": [m(None) | {"target": 25}]}) == "Map 1 target: ≤ 25 % moving"
    assert dmstep.live({"rule": "hs", "maps": maps}) is None
    assert dmstep.live({"rule": "tap", "maps": []}) is None
    assert dmstep.live({"rule": "tap", "maps": [m(3.0)]}) is None  # a session from before the steps


def test_the_review_line() -> None:
    maps = [{"target": 25, "step_kept": False}, {"target": 26, "step_kept": None}, {"target": 26, "step_kept": True}]
    assert dmstep.line({"maps": maps}) == "; steps kept 1/2: ≤ 25/26 %"
    assert dmstep.line({"maps": maps[1:2]}) == dmstep.line({}) == ""


def test_judge_marks_maps_under_tap_from_his_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history.HISTORY.write_text(json.dumps({"drill": "dm", "started": 1, "evidence": {"rules": {"moving_pct": 26.0, "first_shots": 60}}}) + "\n")
    shots = [(float(t), "moving" if t < 260 else "counter") for t in range(240, 300)]  # map 1: 20 of 60
    shots += [(float(t), "moving" if t < 550 else "counter") for t in range(540, 600)]  # map 2: 10 of 60
    a = {"drill": "dm", "mode": "deathmatch", "started": 100}
    r = judge(TWO, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch, a=a)
    assert [(x["target"], x["step_kept"]) for x in r["maps"]] == [(21, False), (25, True)]
    assert dmdrill.report(r).endswith("; steps kept 1/2: ≤ 21/25 %")
    hs = judge(TWO, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch, a=a, rule="hs")
    assert all("target" not in x for x in hs["maps"]) and dmstep.live(hs) is None


def test_the_strip_shows_it_on_the_map() -> None:
    rules = {"rule": "tap", "maps": [m(31.0, shots=12) | {"target": 25}]}
    a = {"drill": "dm", "started": 0.0}
    assert dmhint.hint(a, {"seen_map": True, "on_map": True, "ok_time": True, "rules": rules}, now=10.0) \
        == "Map 1 target: ≤ 25 % moving · now 31 %"
    assert dmhint.hint(a, {"seen_map": True, "ok_time": True, "rules": rules}, now=10.0) is None  # off the map


def test_counter_hard_counts_kept_steps_in_a_row() -> None:
    def dm_(steps: list[bool | None], ok: bool = False, verified: bool = False) -> dict:
        return {"drill": "dm", "evidence": {"verified": verified, "rules": {
            "maps": [{"step_kept": s} for s in steps], "checks": [{"what": dmrule.MOVING_CHECK, "ok": ok}]}}}
    assert not dmrule.counter_hard([dm_([True, True, False]), dm_([True, None, True])])
    assert dmrule.counter_hard([dm_([True, False, True]), dm_([None, True, True])])  # across sessions, unverified too
    assert dmrule.counter_hard([dm_([True, True], ok=False, verified=True), dm_([True])])  # maps, not the session's check
    old = dm_([None], ok=True, verified=True)  # no judged step: the session's check, as before
    assert dmrule.counter_hard([old, old, dm_([True])])
    assert not dmrule.counter_hard([old, dm_([None], ok=True), dm_([True])])  # an unverified session's check: no
