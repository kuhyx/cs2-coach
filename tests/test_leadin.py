"""coach.leadin: Start on strafe runs its flow first, then the taps for the rest of the day (kuhy,
2026-12-17: "Counter-strafe flow ... merge it together with counter-strafe taps")."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_data as G
from coach import leadin
from coach import practice as P
from coach import refill
from coach.launch import PracticeError

DRILLS = {"flow": {"id": "flow", "minutes": 5, "warmup": True},
          "strafe": {"id": "strafe", "minutes": 10, "lead_in": "flow"},
          "spray": {"id": "spray", "minutes": 10}}


@pytest.fixture
def tracker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (50, day))
    return tmp_path / "tracker.json"


def pick(drill: str, day: str | None = None, part: int | None = None) -> tuple:
    return leadin.pick(DRILLS.__getitem__, drill, day, part)


def test_the_lead_in_first_then_the_rest_of_the_day(tracker: Path) -> None:
    assert pick("strafe") == (DRILLS["flow"], 5, None, ["strafe", None, 45])
    assert pick("strafe", "2026-12-19") == (DRILLS["flow"], 5, "2026-12-19", ["strafe", "2026-12-19", 45])


def test_no_lead_in(tracker: Path) -> None:
    assert pick("spray") == (DRILLS["spray"], 50, None, None)
    assert pick("strafe", None, 45) == (DRILLS["strafe"], 45, None, None)  # the part after it


def test_the_lead_in_played_for_that_day_is_not_played_again(tracker: Path) -> None:
    tracker.write_text(json.dumps({"sessions": [
        {"drill": "flow", "date": "2026-12-17", "for": "2026-12-19", "verified": True}]}))
    assert pick("strafe", "2026-12-19")[0] == DRILLS["strafe"]
    assert pick("strafe", "2026-12-20")[0] == DRILLS["flow"]


def test_a_day_without_minutes_keeps_the_lead_ins_length_at_least(tracker: Path,
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (None, None))
    assert pick("strafe")[3] == ["strafe", None, 5]


def test_practice_starts_the_drill_after_its_lead_in() -> None:
    with mock.patch.object(P, "start") as start, mock.patch.object(P, "next_drill") as nxt:
        P._advance(["strafe", "2026-12-19", 45])
    start.assert_called_once_with("strafe", "2026-12-19", 45)
    nxt.assert_not_called()


def test_rule_dm_starts_straight_into_deathmatch_with_no_flow(tracker: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """kuhy, 2026-12-21: "drop this warmup" (Play ahead on Sun 27 Dec opened the Counter-strafe flow, not Rule DM)."""
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (90, day))
    assert "lead_in" not in P._drill("dm")
    assert leadin.pick(P._drill, "dm", "2026-12-27", None) == (P._drill("dm"), 90, "2026-12-27", None)
    assert leadin.pick(P._drill, "dm", None, None)[3] is None


def test_no_more_left_than_the_lead_in_is_the_drill_itself(tracker: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # the lead-in and the rest add up to the minutes left, exactly (kuhy, 2026-12-18: "THE SAME EXACT LOGIC")
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (4, None))
    assert pick("strafe") == (DRILLS["strafe"], 4, None, None)


def test_a_paid_day_refuses_a_drill_but_not_a_running_ones_next_part(tracker: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # kuhy, 2026-12-29: "dont allow me to do extra drill that day"; the drills missed: tests/test_catchup.py
    today = date.today().isoformat()
    owed = {today: 0}
    monkeypatch.setattr(leadin.catchup.lockdays, "owed", lambda: owed)
    for day in (None, today):
        with pytest.raises(PracticeError) as e:
            pick("spray", day)
        assert e.value.code == "paid"
    assert pick("spray", "2099-01-01")[0]["id"] == "spray"
    assert pick("strafe", None, 7)[:2] == (DRILLS["strafe"], 7)
    owed[today] = 5
    assert pick("spray")[0]["id"] == "spray"


def test_a_lead_in_done_early_leaves_its_minutes_to_the_drill(monkeypatch: pytest.MonkeyPatch) -> None:
    """kuhy, 2026-12-30: the flow took 2 of its 5 minutes, the taps the 11 planned at its start, then 3 more on another map:
    "just continue the drill until I do 3 minutes"."""
    left = {"strafe": 14}
    monkeypatch.setattr(leadin.catchup, "minutes", lambda d, day: left.get(d, 0))
    a = {"drill": "flow", "then": ["strafe", None, 11]}
    assert leadin.after(a) == ["strafe", None, 14]
    assert refill.after(a, {"cs2": True}, DRILLS.__getitem__) == ["strafe", None, 14]
    left.clear()  # refused or unknown: the part planned at its start
    assert leadin.after(a) == ["strafe", None, 11]
    assert leadin.after({"then": ["peeks", "2026-12-19"]}) == ["peeks", "2026-12-19"]  # a block of a lead-in: the pick
    assert leadin.after({"then": None}) is None
    assert leadin.after({}) is None
