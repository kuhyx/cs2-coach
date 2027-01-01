"""coach.leadshare: Trade takes a quarter of Saturday instead of half while it is well past its gate and
Peeks is under its own (review 1798830540, idea 4: trade 91.6 % against 60, peeks 27.8 % against 55)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import gui_data as G
from coach import leadin, leadshare
from coach import practice as P

DAY = "2027-01-02"
FULL, SMALL = (0.5, 10), (0.25, 5)


def s(drill: str, value: object, date: str = "2026-12-21", **more: object) -> dict:
    return {"drill": drill, "date": date, "value": value, "verified": True} | more


def pick(*sessions: dict) -> tuple[float, int]:
    return leadshare.pick(P._drill("peeks"), P._drill("trade"), list(sessions))


def test_a_quarter_while_trade_is_well_past_its_gate_and_peeks_is_under_its_own() -> None:
    assert pick(s("trade", 91.6), s("peeks", 38.8), s("peeks", 27.8)) == SMALL  # his 21 Dec
    assert pick(s("trade", 80.0), s("peeks", 54.9)) == SMALL  # a floor-held peeks score is under the gate
    assert pick(s("trade", 79.9), s("peeks", 27.8)) == FULL


def test_half_again_only_once_a_trade_session_falls_under_70() -> None:
    peeks = s("peeks", 30.0)
    assert pick(peeks, s("trade", 85.0), s("trade", 70.0)) == SMALL
    assert pick(peeks, s("trade", 85.0), s("trade", 69.9)) == FULL
    assert pick(peeks, s("trade", 85.0), s("trade", 59.9)) == FULL  # a spot under trade's floor
    assert pick(peeks, s("trade", 85.0), s("trade", 60.0), s("trade", 75.0)) == FULL  # 75 does not bring it back
    assert pick(peeks, s("trade", 60.0), s("trade", 80.0)) == SMALL


def test_half_without_a_score_of_both_or_with_peeks_passing() -> None:
    assert pick() == FULL
    assert pick(s("trade", 91.6)) == FULL
    assert pick(s("peeks", 27.8)) == FULL
    assert pick(s("trade", 91.6), s("peeks", 27.8), s("peeks", 55.0, "2026-12-26")) == FULL


def test_the_last_by_date_and_only_sessions_that_count_for_a_gate() -> None:
    old = s("peeks", 60.0, "2026-12-19")
    assert pick(s("trade", 91.6), s("peeks", 27.8), old) == SMALL
    uncounted = s("trade", 10.0, "2026-12-22", evidence={"log": {"countable": False}})
    no_value = {"drill": "trade", "date": "2026-12-22", "verified": True}
    assert pick(s("trade", 91.6), s("peeks", 27.8), uncounted, no_value, s("trade", None)) == SMALL


def test_a_lead_in_without_the_smaller_share_keeps_its_own() -> None:
    d = {"id": "peeks", "lead_share": 0.5, "target": 55, "higher": True}
    assert leadshare.pick(d, {"id": "trade", "minutes": 10}, [s("trade", 91.6), s("peeks", 27.8)]) == FULL


@pytest.fixture
def start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Start on Peeks for DAY with `left` minutes of it to play and `sessions` logged."""
    monkeypatch.setattr(G, "DATA", tmp_path / "tracker.json")

    def go(left: int, *sessions: dict) -> tuple:
        (tmp_path / "tracker.json").write_text(json.dumps({"sessions": list(sessions)}))
        monkeypatch.setattr(leadin.today, "slot", lambda d, day: (left, DAY))
        d, mins, _, then = leadin.pick(P._drill, "peeks", DAY, None)
        return d["id"], mins, then

    return go


def trade_today(value: float, active_min: int) -> dict:
    return s("trade", value, "2027-01-01", evidence={"active_min": active_min}, **{"for": DAY})


def test_start_plays_a_quarter_of_the_day_and_the_day_keeps_its_minutes(start) -> None:
    before = (s("trade", 91.6), s("peeks", 27.8))
    assert start(130, *before) == ("trade", 32, ["peeks", DAY, 98])
    assert start(12, *before) == ("trade", 5, ["peeks", DAY, 7])  # at least 5 of trade
    assert start(117, *before, trade_today(90.0, 13)) == ("trade", 19, ["peeks", DAY, 98])
    assert start(98, *before, trade_today(90.0, 32)) == ("peeks", 98, None)  # the quarter is played


def test_a_weak_trade_block_brings_the_other_half_back_the_same_day(start) -> None:
    before = (s("trade", 91.6), s("peeks", 27.8))
    assert start(117, *before, trade_today(65.0, 13)) == ("trade", 52, ["peeks", DAY, 65])
