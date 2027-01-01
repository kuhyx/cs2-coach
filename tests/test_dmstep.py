"""coach.dmstep (review 1797531901, idea 2): a moving target per DM map that steps down from his
last maps on that side, on the strip from his first spawn, in the review line and toward counter_hard."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import dmconsole, dmdrill, dmhint, dmlives, dmrule, dmstep, history
from tests.test_dmmaps import TWO, judge


def m(mv: float | None, shots: int = 100, mins: float = 10.0) -> dict:
    return {"min": mins, "first_shots": shots, "moving_pct": mv}


def on(side: str | None, mv: float | None, shots: int = 100, mins: float = 10.0) -> dict:
    return m(mv, shots, mins) | {"side": side}


def dm_(started: int, *maps: dict) -> dict:
    return {"drill": "dm", "started": started, "evidence": {"rules": {"maps": list(maps)}}}


def mark(maps: list[dict], before: float | None, local: bool = False) -> None:
    """dmstep.mark after one session of one map, `before` % moving (None: no session)."""
    dmstep.mark(maps, {"started": 9}, [] if before is None else [dm_(1, m(before))], local)


def test_his_last_maps_on_that_side() -> None:
    a = {"started": 100}
    past = [dm_(10, on("T", 27.8), on("CT", 38.9)), dm_(20, on("T", 18.0, shots=50), on("CT", 42.4)),
            dm_(30, on("CT", 22.7, shots=22)), {"drill": "dm", "started": 40}, {"drill": "dm", "started": 41, "evidence": {}},
            dm_(50, on("T", 1.0)) | {"drill": "strafe"}, dm_(200, on("T", 2.0), on("CT", 2.0))]
    assert dmstep.last(a, past, "T") == pytest.approx(22.9)  # two there: their mean; not the later session's
    assert dmstep.last(a, past, "CT") == 38.9  # one short good map does not set it
    assert dmstep.last(a, past, None) is None
    four = [dm_(10, on("T", 2.0), on("T", 23.1)), dm_(20, on("T", 36.4)), dm_(30, on("T", 14.3))]
    assert dmstep.last(a, four, "T") == 23.1  # maps, not sessions; the 4th back is out


def test_a_map_that_judged_nothing_sets_no_first_target() -> None:
    thin = [on("T", 3.7, shots=19), on("T", None), on("T", 3.7, mins=0.9), on("T", 0.0) | {"kills": 0},
            on("T", 3.7) | {"step_kept": None}]  # the last: an offline game
    assert dmstep.last({"started": 9}, [dm_(1, on("T", 35.1), *thin)], "T") == 35.1
    assert dmstep.last({"started": 9}, [dm_(1, *thin)], "T") is None


def test_each_side_has_its_own_target() -> None:
    maps = [on("T", 18.0), on("CT", 42.4), on("T", 30.0), on("CT", 24.0), on("CT", 20.0), on("T", 24.0)]
    dmstep.mark(maps, {"started": 9}, [dm_(1, on("T", 27.8), on("CT", 38.9))], False)
    # review 1798462069: 18 % with the AK set the M4 map's target to 15 %
    assert [(x["target"], x["step_kept"]) for x in maps] == [
        (23, True), (25, False), (15, False), (25, True), (19, False), (25, True)]


def test_each_map_steps_down_from_the_last() -> None:
    maps = [m(31.0), m(24.0), m(12.0), m(None), m(30.0, shots=19), m(9.0, mins=0.5), m(25.4), m(30.0)]
    mark(maps, 34.2)
    assert [x["target"] for x in maps] == [25, 25, 19, 15, 15, 15, 15, 20]  # never over 25: 34 - 5, then 31 - 5
    assert [x["step_kept"] for x in maps] == [False, True, True, None, None, None, False, False]
    first = [m(16.0)]
    mark(first, 18.0)  # never under the session's 15 %
    assert (first[0]["target"], first[0]["step_kept"]) == (15, False)
    mark(first, None)  # no session before: the cap
    assert (first[0]["target"], first[0]["step_kept"]) == (25, True)
    mark(first, None, True)  # an offline game: nothing judged
    assert first[0]["step_kept"] is None
    edge = [m(25.5), m(24.5)]  # kept as the strip rounds it
    mark(edge, None)
    assert [x["step_kept"] for x in edge] == [False, False] and edge[1]["target"] == 21


def test_a_bad_map_does_not_loosen_the_next_target() -> None:
    maps = [m(39.0), m(34.0), m(23.0)]  # review 1798639088: 34 % was his normal level
    mark(maps, 23.0)
    assert [(x["target"], x["step_kept"]) for x in maps] == [(18, False), (25, False), (25, True)]


def half(shots: int, mv: float | None, counter: float | None) -> dict:
    return {"first_shots": shots, "moving_pct": mv, "counter_of_moving_stops_pct": counter}


def test_the_rest_of_the_map_must_hold_the_target_too() -> None:
    def kept(*halves: dict) -> bool | None:
        maps = [m(22.0) | ({"halves": list(halves)} if halves else {}), m(30.0)]
        mark(maps, None)
        assert maps[1]["target"] == 17  # steps from the whole map, held or not
        return maps[0]["step_kept"]
    first_part = half(50, 14.0, 52.0)
    assert kept(first_part, half(43, 28.0, 19.0)) is False  # over 25 after the first 5 minutes
    assert kept(first_part, half(20, 25.4, 19.0)) is True  # as the strip rounds it
    assert kept(first_part, half(19, 90.0, 0.0)) is True  # too few first shots: judged as before
    assert kept() is True  # no halves (a short map, an old session)
    over = [m(30.0) | {"halves": [first_part, half(30, 5.0, 60.0)]}]
    mark(over, None)
    assert over[0]["step_kept"] is False  # a good rest does not save the whole map
    local = [m(22.0) | {"halves": [first_part, half(43, 28.0, 19.0)]}]
    mark(local, None, True)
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
    mark(maps, None)
    assert [x["step_kept"] for x in maps] == [True, False]


def test_the_strip_line() -> None:
    maps = [m(31.0) | {"target": 25}, m(0.0, mins=0.2) | {"target": 26}, m(28.0, shots=9) | {"target": 26}]
    assert dmstep.live({"rule": "tap", "maps": maps}) == "Moving: ≤ 26 %"  # no "now" before 10
    maps[-1]["first_shots"] = 10
    assert dmstep.live({"rule": "tap", "maps": maps}) == "Moving: 28 % (≤ 26 %)"
    assert dmstep.live({"rule": "tap", "maps": maps[:1]}) == "Moving: 31 % (≤ 25 %)"
    assert dmstep.live({"rule": "tap", "maps": [m(None) | {"target": 25}]}) == "Moving: ≤ 25 %"
    assert dmstep.live({"rule": "hs", "maps": maps}) is None
    assert dmstep.live({"rule": "tap", "maps": []}) is None
    assert dmstep.live({"rule": "tap", "maps": [m(3.0)]}) is None  # a session from before the steps


def test_the_review_line_per_rifle() -> None:
    def x(gun: str | None, target: int, kept: bool | None) -> dict:
        return {"gun": gun, "target": target, "step_kept": kept}
    ak, m4 = "weapon_ak47", "weapon_m4a1_silencer"
    maps = [x(ak, 25, True), x(m4, 25, False), x(ak, 15, None), x(ak, 15, False), x("weapon_galilar", 25, True)]
    assert dmstep.line({"maps": maps}) == "; steps kept AK 1/2 (≤ 25/15 %), M4A1-S 0/1 (≤ 25 %), galilar 1/1 (≤ 25 %)"
    old = [{"target": 25, "step_kept": False}, x(None, 26, True)]  # no side known: no rifle named
    assert dmstep.line({"maps": old}) == "; steps kept 1/2 (≤ 25/26 %)"
    assert dmstep.line({"maps": maps[2:3]}) == dmstep.line({}) == ""


def test_judge_marks_maps_under_tap_from_his_history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    history.HISTORY.write_text(json.dumps(dm_(1, on("T", 26.0), on("CT", 21.0))) + "\n")
    two = [x | {"team": "T" if x["t"] < 310 else "CT"} for x in TWO]
    shots = [(float(t), "moving" if t < 260 else "counter") for t in range(240, 300)]  # map 1: 20 of 60
    shots += [(float(t), "moving" if t < 550 else "counter") for t in range(540, 600)]  # map 2: 10 of 60
    a = {"drill": "dm", "mode": "deathmatch", "started": 100}
    r = judge(two, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch, a=a)
    assert [(x["side"], x["target"], x["step_kept"]) for x in r["maps"]] == [("T", 21, False), ("CT", 16, False)]
    assert dmstep.live(r) == "Moving: 17 % (≤ 16 %)"
    assert "; steps kept AK 0/1 (≤ 21 %), M4A1-S 0/1 (≤ 16 %); " in dmdrill.report(r)
    hs = judge(two, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch, a=a, rule="hs")
    assert all("target" not in x for x in hs["maps"]) and dmstep.live(hs) is None


def test_the_strip_shows_it_on_the_map() -> None:
    rules = {"rule": "tap", "maps": [m(31.0, shots=12) | {"target": 25}]}
    a = {"drill": "dm", "started": 0.0}
    assert dmhint.hint(a, {"seen_map": True, "on_map": True, "ok_time": True, "rules": rules}, now=10.0) \
        == "Moving: 31 % (≤ 25 %)"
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


def test_both_rifles_side_by_side() -> None:
    ak, m4 = {"gun": "weapon_ak47"}, {"gun": "weapon_m4a1_silencer"}
    past = [dm_(1, on("T", 36.4) | ak, on("CT", 31.3) | m4), dm_(2, on("T", 14.3) | ak, on("CT", 34.4) | m4),
            dm_(3, on("T", 90.0, mins=0.5) | ak, on("CT", 90.0) | m4 | {"step_kept": None}),  # short, offline
            dm_(20, on("T", 99.0) | ak)]  # later than this session
    here = [on("T", 14.0) | ak, on("CT", 31.2) | m4, on("CT", 90.0, shots=3) | m4]
    r = dmstep.recent({"started": 9}, past, here, False)
    assert r == {"moving_last3": {"AK": 14.3, "M4A1-S": 31.3}}
    both = "Moving, last 3 maps: AK 14 %, M4A1-S 31 %"
    assert dmstep.said(r) == both and dmstep.line(r) == f"; {both}"
    assert dmstep.recent({"started": 9}, past, here, True)["moving_last3"] == {"AK": 25.35, "M4A1-S": 32.85}  # offline: not this one
    assert dmstep.recent({"started": 9}, [], [on("CT", 20.0)], False) == {"moving_last3": {"M4A1-S": 20.0}}
    assert dmstep.said(dmstep.recent({}, [], [], False)) is dmstep.said({}) is None
    with mock.patch.object(dmstep.dmconsole, "once") as once:
        dmstep.console({}, {"rules": r, "menu": True})
        once.assert_not_called()  # the session still short: no line yet
        dmstep.console({}, {"rules": r, "verified": True})
        once.assert_called_once_with({}, both)


def test_the_judge_keeps_both_rifles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shots = [(float(t), "moving" if t < 245 else "counter") for t in range(240, 300)]  # map 1: 5 of 60 moving
    r = judge(TWO, [(0, 305), (320, 600)], shots, tmp_path, monkeypatch)
    assert r["moving_last3"] == {"AK": 8.3}
    assert "; Moving, last 3 maps: AK 8 %" in dmdrill.report(r)
