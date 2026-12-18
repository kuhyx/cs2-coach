"""Review 1797522606 (idea 2): a 5-minute DM had 303 s elapsed but 3.9 min on the map (queue, map
vote, warmup) and 56 first shots. DM counts only live time (no end-of-map vote either), a DM session
is never shorter than DM_MIN minutes (coach.leadin), and the moving check needs MIN_FIRST_SHOTS."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import dmdrill, dmrule, history, leadin
from coach import gui_data as G
from coach import session_math as sm

DM = {"drill": "dm", "mode": "deathmatch"}
DRILLS = {"flow": {"id": "flow", "minutes": 5}, "dm": {"id": "dm", "minutes": 10, "lead_in": "flow"},
          "strafe": {"id": "strafe", "minutes": 10, "lead_in": "flow"}}


def _s(t: float, phase: str, kills: int) -> dict:
    return {"t": t, "mode": "deathmatch", "phase": phase, "me": True, "kills": kills, "rhs": 0, "gun": "weapon_ak47"}


def test_the_end_of_map_vote_is_no_live_time_nor_kills() -> None:
    ss = [_s(0, "live", 0), _s(10, "live", 2), _s(20, "gameover", 2), _s(30, "gameover", 2)]
    assert sm.windows(DM, ss, now=35) == [(0, 20)]
    assert sm.on_target(DM, ss[-1]) and not sm.on_live(DM, ss[-1])
    assert sm.windows({"drill": "match", "mode": "deathmatch"}, ss, now=35) == [(0, 35)]  # only DM drops it


@pytest.fixture
def slot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list:
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")
    monkeypatch.setattr(history, "load", lambda: [])
    left: list = [50]
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (left[0], day))
    return left


def pick(drill: str, part: int | None = None, drills: dict = DRILLS) -> tuple:
    return leadin.pick(drills.__getitem__, drill, None, part)


def test_a_dm_session_is_never_shorter_than_dm_min(slot: list) -> None:
    assert pick("dm") == (DRILLS["flow"], 5, None, ["dm", None, 45])
    slot[0] = 12  # the flow, then DM for 10, not 7
    assert pick("dm") == (DRILLS["flow"], 5, None, ["dm", None, leadin.DM_MIN])
    slot[0] = None
    assert pick("dm")[3] == ["dm", None, 10]
    slot[0] = 4  # no more left than the flow: DM itself, its 10
    assert pick("dm") == (DRILLS["dm"], 10, None, None)
    assert pick("strafe") == (DRILLS["strafe"], 4, None, None)  # other drills: the minutes left, exactly
    assert pick("dm", part=5)[:2] == (DRILLS["dm"], 10)
    slot[0] = 5  # his session: 5 picked, 10 played
    assert pick("dm", drills=DRILLS | {"dm": {"id": "dm", "minutes": 10}})[:2] == ({"id": "dm", "minutes": 10}, 10)


def test_dm_min_with_the_flow_played_that_day(slot: list, tmp_path: Path) -> None:
    (tmp_path / "tracker.json").write_text(json.dumps({"sessions": [
        {"drill": "flow", "date": "2026-12-18", "for": "2026-12-18", "verified": True}]}))
    slot[0] = 5
    assert leadin.pick(DRILLS.__getitem__, "dm", "2026-12-18", None) == (DRILLS["dm"], 10, "2026-12-18", None)


def test_the_moving_check_needs_min_first_shots() -> None:
    check = dmdrill._check(dmrule.MOVING_CHECK, 30.4, 15.0, False)
    assert dmrule.moving(check, dmrule.MIN_FIRST_SHOTS) == check and check["ok"] is False
    few = dmrule.moving(check, 40)
    assert (few["value"], few["ok"], few["info"]) == (30.4, None, True)
    line = dmdrill.report({"rule": "tap", "checks": [few]})
    assert "first shots on the move (%) 30.4 (info, target <= 15.0)" in line
