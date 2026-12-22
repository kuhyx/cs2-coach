"""coach.dmgun: one rifle a session, the one of his first rifle kill, and his DM sessions
compared per gun in the review."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import dmdrill, dmgun, dmhint, review
from tests.test_dmdrill import A, s
from tests.test_review import DM, _h

AK, M4, USP = "weapon_ak47", "weapon_m4a1_silencer", "weapon_usp_silencer"
GUNS = [AK, M4, USP]


def test_the_first_rifle_kill_picks_the_session_gun() -> None:
    by = {"?": [1], "weapon_knife": [1], USP: [1], M4: [2], AK: [3]}  # kill order
    assert dmgun.pick(by, GUNS) == (M4, {M4, USP})
    assert dmgun.pick({USP: [1], "?": [1]}, GUNS) == (None, set(GUNS))  # no rifle kill yet: all count
    assert dmgun.pick({AK: [1]}, [AK]) == (AK, {AK})


def judge(tmp: Path, ss: list[dict]) -> dict:
    """judge() with his three guns under "tap", 10 % moving first shots and no shots logged."""
    (tmp / "dm.json").write_text(json.dumps({"guns": GUNS, "rule": "tap"}))
    first = {"first_shots": 20, "moving_pct": 10.0}
    with mock.patch.object(dmdrill, "analyze_log_window", return_value=first):
        return dmdrill.judge(A, ss, [], [], [(0, 600)], 600.0, tmp, tmp)["rules"]


def test_only_the_session_rifle_and_the_pistol_count(tmp_path: Path) -> None:
    r = judge(tmp_path, [s(0, 0), s(1, 1, gun=USP), s(2, 3, gun=M4), s(3, 7, gun=AK), s(4, 8, gun=M4)])
    assert (r["gun"], r["kills"], r["counted"], r["lost"]) == (M4, 8, 4, {AK: 4})
    assert r["checks"][0]["value"] == 50.0 and r["checks"][0]["ok"] is False  # "your guns": M4 + USP
    assert "rule tap, guns m4a1_silencer (CT), 4/8 kills counted" in dmdrill.report(r)  # a CT map: his USP (coach.dmside)
    assert dmhint.warning(r) == "Not your gun (ak47; this side: m4a1_silencer): 4 kills not counted"  # one sentence


def test_no_rifle_kill_leaves_every_gun_of_his(tmp_path: Path) -> None:
    r = judge(tmp_path, [s(0, 0, gun=None), s(1, 2, gun="?")])  # no side known (coach.dmside)
    assert (r["gun"], r["counted"], r["lost"]) == (None, 0, {"?": 2})
    assert dmdrill.report(r).startswith("rule tap, 0/2 kills counted")
    r = judge(tmp_path, [s(0, 0), s(1, 2, gun=USP)])  # a CT map: its rifle before a kill with it
    assert (r["gun"], r["counted"], r["lost"]) == (M4, 2, {})


def test_a_session_gun_from_rules_or_its_kills() -> None:
    assert dmgun.of({"gun": AK, "by_gun": {M4: 9}}) == AK
    assert dmgun.of({"by_gun": {AK: 34}}) == AK
    assert dmgun.of({"by_gun": {M4: 30, USP: 1, "?": 2}}) == M4
    assert dmgun.of({"by_gun": {AK: 105, M4: 83, "?": 27}}) == dmgun.MIXED  # the old 90-min sessions
    assert dmgun.of({"by_gun": {USP: 1, "?": 2}}) is None
    assert dmgun.of({}) is None


def test_the_review_compares_dm_sessions_per_gun() -> None:
    rules = {"rule": "tap", "kills": 30, "counted": 28, "kept": True, "checks": []}
    h = [_h("dm", why="logged", rules=rules | {"by_gun": {AK: 34}}, score=29.4),
         _h("dm", why="logged", rules=rules | {"by_gun": {M4: 30}}, score=36.6),
         _h("dm", why="logged", rules=rules | {"gun": M4, "moving_pct": 30.0}, score=41.1),
         _h("dm", why="logged", rules=rules | {"gun": M4, "moving_pct": 35.0}, score=44.1),
         _h("dm", why="logged", rules=rules | {"by_gun": {USP: 2}}, score=3.0),  # no rifle: no gun
         _h("dm", why="no_queue", rules=rules | {"gun": AK})]  # no score: not compared
    facts, _ = review.drill(DM, h, [])
    assert ("per gun: ak47: 1 session(s), score 29.4; "
            "m4a1_silencer: 3 session(s), score 36.6 to 44.1, moving first shots 32.5 %") in facts
    assert dmgun.per_gun([_h("dm", rules=rules)]) == []
