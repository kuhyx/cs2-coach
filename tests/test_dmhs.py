"""coach.dmhs (review 1797584299, idea 0; per rifle: review 1798462069, idea 2): under the tap rule
each rifle's headshot kills are checked against his baseline with it, info until 2 kept tap
sessions, and shown in the review line and on his console."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

from coach import dmconsole, dmdrill, dmhs, dmstep, history
from tests.test_dmdrill import s

AK, M4 = "weapon_ak47", "weapon_m4a1_silencer"


def mp(gun: str | None, kills: int, hs: int) -> dict:
    return {"gun": gun, "kills": kills, "hs": hs, "min": 10.0}


def dm(started: float, *maps: dict, rule: str = "tap", kept: bool | None = False, drill: str = "dm",
       verified: bool = True) -> dict:
    return {"drill": drill, "started": started,
            "evidence": {"verified": verified, "rules": {"rule": rule, "kept": kept, "maps": list(maps)}}}


def test_baseline_the_median_of_his_last_10_maps_with_the_rifle_before_this_session() -> None:
    a = {"started": 100.0}
    past = [dm(1, mp(AK, 20, 20)), dm(2, mp(AK, 20, 14), mp(M4, 20, 7)), dm(3, mp(AK, 9, 0), mp(None, 20, 1)),
            dm(4, mp(AK, 10, 5)), dm(5, mp(AK, 20, 1), drill="spray"), dm(200, mp(AK, 20, 1))]
    assert dmhs.baseline(a, past, AK) == 70.0  # 100, 70, 50: not 9 kills, no rifle known, spray, later
    assert dmhs.baseline(a, past, M4) == 35.0
    assert dmhs.baseline(a, past + [dm(6, *[mp(AK, 10, 6)] * 10)], AK) == 60.0  # the 10 latest maps only
    old = {"drill": "dm", "started": 1.0, "evidence": {"rules": {"hs_pct": 90.0}}}  # before the maps
    assert dmhs.baseline(a, [old, {"drill": "dm", "started": 2.0}], AK) is None


def test_rifles_over_this_sessions_maps_with_10_kills() -> None:
    a = {"started": 100.0}
    maps = [mp(M4, 47, 11), mp(AK, 19, 17), mp(M4, 13, 4), mp(AK, 9, 0), mp(None, 30, 3)]
    assert dmhs.rifles(a, maps, [dm(1, mp(AK, 32, 23))]) == {M4: {"pct": 25.0, "baseline": None},
                                                             AK: {"pct": 89.5, "baseline": 71.9}}
    assert dmhs.rifles(a, [mp(AK, 9, 9)], []) == {} == dmhs.rifles(a, [], [])


def test_hard_after_2_kept_tap_sessions() -> None:
    a = {"started": 100.0}
    assert not dmhs.hard(a, [dm(1, kept=True), dm(2, rule="hs", kept=True), dm(3, kept=None), dm(200, kept=True)])
    assert dmhs.hard(a, [dm(1, kept=True), dm(2, kept=False), dm(3, kept=True)])
    assert not dmhs.hard(a, [dm(1, kept=True), dm(2, kept=True, verified=False)])  # a partial does not count


def test_checks_one_per_rifle_info_then_hard() -> None:
    hs = {AK: {"pct": 89.5, "baseline": 71.9}, M4: {"pct": 23.4, "baseline": 44.4}}
    info = dmhs.checks(hs, False)
    assert info == [{"what": "AK headshot kills (%)", "value": 89.5, "limit": 61.9, "higher": True, "ok": None, "info": True},
                    {"what": "M4A1-S headshot kills (%)", "value": 23.4, "limit": 34.4, "higher": True, "ok": None, "info": True}]
    assert "M4A1-S headshot kills (%) 23.4 (info, target >= 34.4)" in dmdrill.report({"checks": info})
    assert [(c["ok"], "info" in c) for c in dmhs.checks(hs, True)] == [(True, False), (False, False)]
    assert dmhs.checks({}, True) == []


def test_each_rifle_has_its_own_floor() -> None:
    def limits(base: float | None) -> list[float]:
        return [c["limit"] for c in dmhs.checks({g: {"pct": 30.0, "baseline": base} for g in (AK, M4, "weapon_famas")}, True)]
    assert limits(None) == limits(30.0) == [40.0, 25.0, 25.0] and limits(55.0) == [45.0] * 3


def test_line() -> None:
    hs = {AK: {"pct": 89.5, "baseline": 71.9}, "weapon_famas": {"pct": 23.4, "baseline": None}}
    assert dmhs.line({"hs_rifles": hs}) == "; HS AK 90 % (baseline 72 %), famas 23 %"
    assert dmhs.line({"hs_rifles": {}}) == dmhs.line({}) == ""


def test_line_of_a_session_from_before_the_rifles_were_apart() -> None:
    assert dmhs.line({"hs_pct": 37.2, "hs_baseline": 53.4}) == "; HS 37 % (baseline 53 %)"
    assert dmhs.line({"hs_pct": 37.2, "hs_baseline": None}) == "; HS 37 %"
    assert dmhs.line({"hs_pct": 37.2}) == "" and dmhs.line({"hs_pct": None, "hs_baseline": 50.0}) == ""


def test_a_finished_map_on_his_console() -> None:
    rules = {"maps": [mp(AK, 20, 18), mp(M4, 9, 1), mp(M4, 20, 5)],
             "hs_rifles": {AK: {"pct": 90.0, "baseline": 71.9}, M4: {"pct": 25.0, "baseline": None}}}
    for ev in ({"rules": rules}, {"rules": rules, "menu": True}):  # still on map 3, then in CS2's menu
        dmstep.console({"started": 1}, ev)
    assert [x[9:] for x in dmconsole.LOG.read_text().splitlines()] == ["Map 1 HS AK 90 % (baseline 72 %)", "Map 3 HS M4A1-S 25 %"]
    assert dmhs.said(1, mp(AK, 20, 18), {"rule": "hs", "hs_rifles": {}}) is None
    assert dmhs.said(1, mp(AK, 20, 18), {}) is None  # a session from before


def judged(past: list[dict]) -> dict:
    """A session of one AK map, 10 kills with 2 headshots, after these."""
    history.HISTORY.write_text("".join(json.dumps(h) + "\n" for h in past))
    first = {"first_shots": 60, "moving_pct": 10.0, "counter_of_moving_stops_pct": 50.0}
    ss = [s(0, 0), s(1, 8, 2), s(2, 10, 2, "weapon_knife")]
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dmdrill.dmshots, "first", return_value=first):
        return dmdrill.judge({"mode": "deathmatch", "started": 100.0}, ss, [Path("x.csv.gz")], [], [(0, 600)], 600.0,
                             Path(tmp), Path(tmp))["rules"]


def test_judge_breaks_the_tap_session_on_headshots_once_hard() -> None:
    r = judged([dm(1, mp(AK, 20, 12), kept=True), dm(2, mp(AK, 20, 10), mp(M4, 20, 1), kept=True), dm(3, mp(AK, 20, 14))])
    hs = next(c for c in r["checks"] if c["what"] == "AK headshot kills (%)")
    assert (r["hs_rifles"], hs["limit"], hs["ok"], r["kept"]) == ({AK: {"pct": 20.0, "baseline": 60.0}}, 50.0, False, False)
    assert "AK headshot kills (%) 20.0 (BROKE, >= 50.0)" in dmdrill.report(r)
    assert "; HS AK 20 % (baseline 60 %)" in dmdrill.report(r)


def test_judge_keeps_the_session_while_info() -> None:
    r = judged([])
    assert r["kept"] is True and "AK headshot kills (%) 20.0 (info, target >= 40.0)" in dmdrill.report(r)
