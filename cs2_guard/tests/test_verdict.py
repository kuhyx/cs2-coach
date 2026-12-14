# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
from __future__ import annotations

from datetime import date, datetime, timedelta

from cs2_guard._constants import quota_for
from cs2_guard._verdict import decide
from cs2_guard.tests.conftest import KEY, NOON, World

DAY = NOON.date()


def test_quota_follows_the_tutor_proportions() -> None:
    week = [quota_for(date(2026, 12, 14) + timedelta(days=i)) for i in range(7)]
    assert week == [80, 40, 40, 40, 80, 130, 130]
    assert sum(week) == 540


def test_owed_minutes_lock() -> None:
    v = decide()
    assert v.locked and v.reason == "minutes owed" and (v.minutes, v.quota) == (0, 40)


def test_verified_minutes_add_up_to_the_quota(world: World) -> None:
    world.credit(DAY, 25)
    assert decide().locked
    world.credit(DAY, 15)
    v = decide()
    assert not v.locked and v.minutes == 40


def test_other_days_and_forged_rows_do_not_count(world: World) -> None:
    world.credit(DAY - timedelta(days=1), 60)
    world.credit(DAY, 60, key=b"forged")
    assert decide().minutes == 0


def test_free_and_sick_days_open(world: World) -> None:
    world.free.add(DAY)
    assert decide().reason == "free day"
    world.free.clear()
    world.sick.add(DAY)
    assert not decide().locked


def test_before_nine_and_before_the_plan_open() -> None:
    assert decide(NOON.replace(hour=8)).reason == "before 09:00"
    assert not decide(datetime(2026, 12, 14, 12).astimezone()).locked


def test_a_hold_stands_down_but_the_debt_stays(world: World) -> None:
    world.hold = True
    assert decide().held
    assert decide(honor_hold=False).locked


def test_unreadable_ledger_stays_locked(world: World) -> None:
    world.ledger.write_text("{not json")
    v = decide()
    assert v.locked and v.reason == "ledger unreadable"
    assert KEY  # the key is fine: only the ledger broke


def test_missing_key_stays_locked(world: World, monkeypatch) -> None:
    from cs2_guard import _verdict

    monkeypatch.setattr(_verdict, "KEY_FILE", world.ledger.parent / "nope.key")
    assert decide().reason == "ledger unreadable"
