"""coach.excused: what the week did not ask of a day when he started it stays off it (kuhy, 2026-12-30: "I am pretty sure
i did counter strafe")."""
from __future__ import annotations

from datetime import date, timedelta

from coach import excused, gui_data

DAY = date.today()
ISO = DAY.isoformat()


def test_a_day_begun_keeps_the_most_it_was_excused_of() -> None:
    assert excused.load() == {}
    excused.keep(DAY, 0, False)
    assert not excused.FILE.exists()  # nothing to keep
    excused.keep(DAY, 23, False)
    excused.keep(DAY, 5, True)  # its next block: what was kept holds
    assert excused.load() == {ISO: 23}
    excused.keep(DAY, 26, True)
    assert excused.load() == {ISO: 26}
    excused.keep(DAY, 4, False)  # nothing of it was played: only this start counts
    assert excused.load() == {ISO: 4}


def test_days_long_gone_are_dropped_and_a_broken_file_is_empty() -> None:
    excused.keep(DAY - timedelta(days=9), 7, False)
    excused.keep(DAY, 3, False)
    assert excused.load() == {ISO: 3}
    for bad in ("nope", "[1]"):
        excused.FILE.write_text(bad)
        assert excused.load() == {}


def test_the_plan_every_reader_gets_holds_the_excused_minutes() -> None:
    assert "excused" not in gui_data.plan()
    excused.keep(DAY, 23, False)
    assert gui_data.plan()["excused"] == {ISO: 23}
