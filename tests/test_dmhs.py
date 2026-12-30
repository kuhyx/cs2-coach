"""coach.dmhs (review 1797584299, idea 0): under the tap rule his headshot kills are checked
against his baseline, info until 2 kept tap sessions, and shown in the review line."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

from coach import dmdrill, dmhs, history
from tests.test_dmdrill import s


def dm(started: float, hs_pct: float | None = None, kills: int = 0, hs: int = 0, rule: str = "tap",
       kept: bool | None = False, drill: str = "dm", verified: bool = True) -> dict:
    rules = {"rule": rule, "kept": kept} | ({} if hs_pct is None else {"hs_pct": hs_pct})
    return {"drill": drill, "started": started, "evidence": {"verified": verified, "kills": kills, "hs": hs, "rules": rules}}


def test_pct_of_his_own_guns_kills() -> None:
    assert dmhs.pct([[8, 2, {}], [2, 1, {}]]) == 30.0
    assert dmhs.pct([]) is None and dmhs.pct([[0, 0, {}]]) is None


def test_baseline_the_median_of_his_last_5_dm_sessions_before_this_one() -> None:
    a = {"started": 100.0}
    past = [dm(1, 90.0), dm(2, None, 10, 5), dm(3, 60.0), dm(4, None), dm(5, 40.0), dm(6, 55.0), dm(7, 70.0),
            dm(8, 30.0, drill="spray"), dm(200, 10.0)]  # 90 is 6th back; spray and later ones don't count
    assert dmhs.baseline(a, past) == 55.0  # 50 (GSI's, no hs_pct kept), 60, 40, 55, 70
    assert dmhs.baseline(a, [dm(4, None)]) is None and dmhs.baseline(a, []) is None


def test_hard_after_2_kept_tap_sessions() -> None:
    a = {"started": 100.0}
    assert not dmhs.hard(a, [dm(1, kept=True), dm(2, rule="hs", kept=True), dm(3, kept=None), dm(200, kept=True)])
    assert dmhs.hard(a, [dm(1, kept=True), dm(2, kept=False), dm(3, kept=True)])
    assert not dmhs.hard(a, [dm(1, kept=True), dm(2, kept=True, verified=False)])  # a partial does not count


def test_check_info_then_hard_with_its_floor() -> None:
    assert dmhs.check(37.2, 55.8, False) == {"what": dmhs.CHECK, "value": 37.2, "limit": 45.8, "higher": True,
                                              "ok": None, "info": True}
    assert dmhs.check(37.2, 45.0, True) == {"what": dmhs.CHECK, "value": 37.2, "limit": 40.0, "higher": True, "ok": False}
    assert dmhs.check(None, None, True)["ok"] is None and dmhs.check(41.0, None, True)["ok"] is True
    assert "headshot kills (%) 37.2 (info, target >= 45.8)" in dmdrill.report({"checks": [dmhs.check(37.2, 55.8, False)]})


def test_line() -> None:
    assert dmhs.line({"hs_pct": 37.2, "hs_baseline": 53.4}) == "; HS 37 % (baseline 53 %)"
    assert dmhs.line({"hs_pct": 37.2, "hs_baseline": None}) == "; HS 37 %"
    assert dmhs.line({"hs_pct": 37.2}) == "" and dmhs.line({"hs_pct": None, "hs_baseline": 50.0}) == ""


def test_judge_breaks_the_tap_session_on_headshots_once_hard() -> None:
    past = [dm(1, 60.0, kept=True), dm(2, 50.0, kept=True), dm(3, 70.0)]
    history.HISTORY.write_text("".join(json.dumps(h) + "\n" for h in past))
    first = {"first_shots": 60, "moving_pct": 10.0, "counter_of_moving_stops_pct": 50.0}
    ss = [s(0, 0), s(1, 8, 2), s(2, 10, 2, "weapon_knife")]
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dmdrill.dmshots, "first", return_value=first):
        r = dmdrill.judge({"mode": "deathmatch", "started": 100.0}, ss, [Path("x.csv.gz")], [], [(0, 600)], 600.0,
                          Path(tmp), Path(tmp))["rules"]
    hs = next(c for c in r["checks"] if c["what"] == dmhs.CHECK)
    assert (r["hs_pct"], r["hs_baseline"], hs["limit"], hs["ok"], r["kept"]) == (25.0, 60.0, 50.0, False, False)
    assert "headshot kills (%) 25.0 (BROKE, >= 50.0)" in dmdrill.report(r)
    assert "; HS 25 % (baseline 60 %)" in dmdrill.report(r)
