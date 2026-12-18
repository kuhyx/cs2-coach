"""coach.leadin: Start on strafe runs its flow first, then the taps for the rest of the day (kuhy,
2026-12-17: "Counter-strafe flow ... merge it together with counter-strafe taps")."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_data as G
from coach import leadin
from coach import practice as P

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


def test_rule_dm_starts_with_the_flow_then_dm_for_the_rest_of_sunday(tracker: Path,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    """Review 1797520982 (idea 4): straight into DM at 4.3 % counter-strafes; the flow warms the stop up first."""
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (90, day))
    lead, mins, ahead, then = leadin.pick(P._drill, "dm", "2026-12-20", None)
    assert (lead["id"], mins, ahead, then) == ("flow", 5, "2026-12-20", ["dm", "2026-12-20", 85])
    assert leadin.pick(P._drill, *then)[:2] == (P._drill("dm"), 85)  # no flow again before the DM part


def test_no_more_left_than_the_lead_in_is_the_drill_itself(tracker: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # the lead-in and the rest add up to the minutes left, exactly (kuhy, 2026-12-18: "THE SAME EXACT LOGIC")
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (4, None))
    assert pick("strafe") == (DRILLS["strafe"], 4, None, None)
