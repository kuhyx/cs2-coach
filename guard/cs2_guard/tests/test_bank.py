# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The minutes bank: minutes over a day's quota pay the days after (kuhy, 2026-12-17)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import tkinter as tk

import pytest

from cs2_guard import _bank, _cli, _drills
from cs2_guard._constants import BANK_CAP, BANK_FROM, MATCH
from cs2_guard._lock_view import fill_vars, make_vars
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import World

THU = BANK_FROM  # 2026-12-17, a Thursday: 40 min
FRI = THU + timedelta(days=1)  # 80 min


def at(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, 12).astimezone()


def test_minutes_over_the_quota_pay_the_next_days_in_order(world: World) -> None:
    world.credit(THU, 160)  # 120 over Thursday's 40
    v = decide(at(FRI))
    assert not v.locked and v.reason == "paid ahead" and (v.minutes, v.banked, v.paid) == (0, 120, 80)
    sat = decide(at(FRI + timedelta(days=1)))  # Friday drew 80: 40 left for Saturday's 130
    assert sat.locked and sat.banked == 40 and sat.paid == 40


def test_own_minutes_go_first_and_a_short_day_draws_only_its_gap(world: World) -> None:
    world.credit(THU, 100)
    world.credit(FRI, 50)
    assert decide(at(FRI)).reason == "paid ahead"  # 50 + 60 banked >= 80
    assert decide(at(FRI + timedelta(days=1))).banked == 30


def test_a_free_or_sick_day_banks_everything(world: World) -> None:
    world.sick.add(THU)
    world.credit(THU, 30)
    assert decide(at(FRI)).banked == 30


def test_days_before_the_bank_bank_nothing_and_the_bank_is_capped(world: World) -> None:
    world.credit(THU - timedelta(days=1), 500)
    assert decide(at(FRI)).banked == 0
    world.credit(THU, 2000)
    assert decide(at(FRI)).banked == BANK_CAP


def test_a_bad_day_pool_counts_as_a_normal_day(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(day: date, **_k: object) -> bool:
        raise OSError(day)

    monkeypatch.setattr("freedays.is_free_day", broken)
    assert _bank.asks(THU) == 40


def test_status_and_the_lock_show_the_bank(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    world.credit(THU, 100)
    assert _cli.main(["status", "--at", "2026-12-18T12:00"]) == 0
    assert "locked: minutes owed (2026-12-18: 0/80 verified CS2 min, 60 banked)" in capsys.readouterr().out
    root = tk.Tk()
    try:
        shared = make_vars(root)
        fill_vars(shared, decide(at(FRI)))
        assert shared.minutes.get() == "0 / 80 min  (+60 banked)"
        assert shared.fraction.get() == pytest.approx(0.75)
    finally:
        root.destroy()


def test_ahead_runs_the_bank_on_past_today(world: World) -> None:
    world.credit(THU, 104)  # 64 over: Friday owes 16, the weekend all of it
    world.sick.add(FRI + timedelta(days=3))  # Monday asks nothing
    days = _bank.ahead(THU, {THU.isoformat(): 104, FRI.isoformat(): 10}, 5)
    assert [(d["asks"], d["minutes"], d["bank"], d["owed"]) for d in days] == [
        (40, 104, 0, 0), (80, 10, 64, 6), (130, 0, 0, 130), (130, 0, 0, 130), (0, 0, 0, 0)]
    assert days[0]["day"] == "2026-12-17"


def test_drills_left_is_the_rest_of_the_week_off_the_bank_and_its_games(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """kuhy, 2026-12-30: "thats 323 minutes ... but 8.6 - 1.9 is 6.7 (!!!)": one count for the coach's
    week card and its days ahead."""
    del world
    monkeypatch.setattr(_drills, "week_cap", lambda day: 60)
    days = _bank.ahead(THU, {THU.isoformat(): 104, FRI.isoformat(): 10}, 5)
    short = [d["asks"] - d["minutes"] - d["bank"] for d in days]
    assert short[1:4] == [6, 130, 130]  # Thursday is paid, 60 of the 266 are the week's game hour
    assert days[3]["games_owed"] == 60
    assert [d["drills_left"] for d in days[:4]] == [206, 206, 200, 70]
    # the days asked for end on Monday: its week still counts to its own Sunday
    week = _bank.ahead(THU + timedelta(days=4), {}, 7)
    assert days[4]["drills_left"] == week[0]["drills_left"] == sum(d["asks"] for d in week) - 60
    # drills paid it all, the game hour is still owed: no drill left, never less than none
    assert [d["drills_left"] for d in _bank.ahead(THU, {THU.isoformat(): 380}, 4)] == [0] * 4


def test_owed_prints_the_days_ahead_as_json(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    world.credit(THU, 300)  # 260 over: Friday 80, Saturday 130, 50 left for Sunday
    assert _cli.main(["owed", "--day", "2026-12-17", "--days", "4"]) == 0
    days = json.loads(capsys.readouterr().out)
    # but the bank pays no game minutes: Sunday's (at most its quota), no day before it asks any
    assert [d["owed"] for d in days] == [0, 0, 0, 130]
    assert [d["games_owed"] for d in days] == [0, 0, 0, 130]


def test_owed_without_a_day_starts_today(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    del world
    assert _cli.main(["owed"]) == 0
    days = json.loads(capsys.readouterr().out)
    assert len(days) == 7 and days[0]["day"] == date.today().isoformat()


def test_owed_fails_on_an_unreadable_ledger(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    world.ledger.write_text("not json")
    assert _cli.main(["owed"]) == 1
    out = capsys.readouterr()
    assert out.out == "" and "cannot read the CS2 ledger" in out.err


def test_owed_carries_last_weeks_extra_game_minutes_into_this_one(
        world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """One source for the coach app's week card: the 36 min over last week's hour (kuhy, 2026-12-21)."""
    monkeypatch.setattr(_drills, "week_cap", lambda day: 60)
    world.credit(date(2026, 12, 19), 60, drill=MATCH)
    world.credit(date(2026, 12, 20), 36, drill=MATCH)
    assert _cli.main(["owed", "--day", "2026-12-20", "--days", "2"]) == 0
    days = json.loads(capsys.readouterr().out)
    assert [d["games_carry"] for d in days] == [0, 36]
