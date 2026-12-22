"""coach.dmside (review 1797840757): one rifle per side, AK with the Glock on T maps, M4A1-S with
the USP on CT maps, both toward the session score; each map marked with its side and rifle."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import dmdrill, dmgun, dmhint, dmoffgun, dmside, review
from coach.session_math import gsi_sample
from tests.test_review import DM, _h

A = {"mode": "deathmatch"}
AK, M4, USP, GLOCK = "weapon_ak47", "weapon_m4a1_silencer", "weapon_usp_silencer", "weapon_glock"
GUNS = [AK, M4, USP]


def s(t: float, kills: int | None, gun: str | None, team: str | None = None, phase: str = "live") -> dict:
    return {"t": t, "map": "de_dust2", "mode": "deathmatch", "phase": phase, "me": True, "kills": kills, "rhs": 0,
            "gun": gun, "team": team}


def test_a_maps_side_from_his_team_else_his_pistol_else_any_gun() -> None:
    assert dmside.side([s(0, 0, GLOCK, "CT"), s(1, 0, AK, "CT"), s(2, 0, AK, "T")]) == "CT"
    assert dmside.side([s(0, 0, AK), s(1, 0, AK), s(2, 0, USP)]) == "CT"  # the pistol beats a picked-up AK
    assert dmside.side([s(0, 0, AK), s(1, 0, "weapon_knife")]) == "T"
    assert dmside.side([s(0, 0, "weapon_knife"), s(1, 0, "weapon_deagle")]) is None
    assert dmside.side([s(0, 0, AK) | {"me": False}]) is None  # someone else's posts
    assert gsi_sample({"player": {"team": "CT"}})["team"] == "CT"


def test_a_sides_rifle_and_pistols() -> None:
    assert dmside.guns_of("T", GUNS, {}) == (AK, {AK, GLOCK})
    assert dmside.guns_of("CT", GUNS, {}) == (M4, {M4, USP})
    assert dmside.guns_of("CT", [AK], {}) == (M4, {M4, USP, "weapon_hkp2000"})  # none of his on CT: DEFAULT's
    galil = "weapon_galilar"
    assert dmside.guns_of("T", [AK, galil, "weapon_deagle"], {galil: [1], AK: [2]}) == (galil, {galil, "weapon_deagle", GLOCK})
    assert dmside.guns_of("T", [AK, "weapon_tec9"], {}) == (AK, {AK, "weapon_tec9"})  # his own T pistol: no Glock added


def test_move_takes_a_maps_kills_to_their_new_name() -> None:
    by = {AK: [3, 1, {"still": 3}]}
    dmside._move(by, AK, "weapon_ak47 on CT", [3, 2, {"still": 3, "moving": 1}])
    assert by == {"weapon_ak47 on CT": [3, 1, {"still": 3, "moving": 0}]}


def judge(tmp: Path, ss: list[dict], wins: list[tuple[float, float]]) -> dict:
    (tmp / "dm.json").write_text(json.dumps({"guns": GUNS, "rule": "tap"}))
    with mock.patch.object(dmdrill, "analyze_log_window", return_value={"first_shots": 20, "moving_pct": 10.0}):
        return dmdrill.judge(A, ss, [], [], wins, 300.0, tmp, tmp)["rules"]


def test_both_sides_count_and_the_other_sides_rifle_does_not(tmp_path: Path) -> None:
    t_map = [s(0, 0, GLOCK), s(10, 3, AK), s(20, 4, M4), s(30, 6, GLOCK), s(100, 6, AK)]  # a picked-up M4 kill
    ct_map = [s(110, 0, USP), s(120, 4, M4), s(130, 5, AK), s(140, 6, USP), s(200, 6, M4)]
    blind = [s(210, 0, None), s(220, 2, "weapon_knife"), s(300, 2, None)]  # nothing tells his side
    over = [s(105, None, None, phase="gameover"), s(205, None, None, phase="gameover")]
    r = judge(tmp_path, sorted(t_map + ct_map + blind + over, key=lambda x: x["t"]), [(0, 100), (110, 200), (210, 300)])
    assert (r["kills"], r["counted"], r["sides"], r["side"], r["gun"]) == (14, 10, {"T": AK, "CT": M4}, "CT", M4)
    assert r["lost"] == {"weapon_m4a1_silencer on T": 1, "weapon_ak47 on CT": 1, "weapon_knife": 2}
    assert [(m["side"], m["gun"], m["kills"], m["counted"]) for m in r["maps"]] == [
        ("T", AK, 6, 5), ("CT", M4, 6, 5), (None, None, 2, 0)]
    line = dmdrill.report(r)
    assert line.startswith("rule tap, guns ak47 (T) / m4a1_silencer (CT), 10/14 kills counted")
    assert "lost 4 to: knife 2, m4a1_silencer on T 1, ak47 on CT 1" in line
    assert dmhint.warning(r) == "Not your gun (knife, m4a1_silencer on T, ak47 on CT; this side: m4a1_silencer): 4 kills not counted"
    assert dmoffgun.warn(r | {"in_hand": {"gun": AK, "since": 0.0}}, 10.0) == "Not your gun: buy M4A1-S"  # his side's rifle only
    assert dmside.label({"gun": AK}) == ", gun ak47" and dmside.label({}) == ""
    by = dmgun.rifles(r)
    assert by == {AK: {"score": 29.4, "moving": None}, M4: {"score": 33.3, "moving": None}}
    h = [_h("dm", why="logged", rules={"by_gun": {AK: 34}, "kills": 34, "counted": 30, "checks": []}, score=29.4),
         _h("dm", why="logged", rules=r, score=20.0)]
    facts, _ = review.drill(DM, h, [])
    assert "per gun: ak47: 2 session(s), score 29.4 to 29.4; m4a1_silencer: 1 session(s), score 33.3" in facts


def test_moving_over_a_rifles_maps_is_weighted_by_first_shots() -> None:
    maps = [{"gun": AK, "min": 10.0, "counted": 20, "first_shots": 30, "moving_pct": 10.0},
            {"gun": AK, "min": 10.0, "counted": 10, "first_shots": 10, "moving_pct": 30.0},
            {"gun": M4, "min": 0.0, "counted": 5}, {"gun": None, "min": 9.0}]
    assert dmgun.rifles({"maps": maps}) == {AK: {"score": 15.0, "moving": 15.0}}
    assert dmgun.rifles({}) == {}
