"""coach.catchup: on a day the bank paid, the drills missed this week still start; nothing else does (kuhy, 2026-12-30:
"wth is with those missed drills on tuesday and wednesday, WHY WERE THEY NOT SHOWN AS TO BE DONE TODAY"; "if it is
ALREADY PAID Thursday ... WHY ... am I able to click on it")."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from coach import catchup, gui_data, history, lockdays
from coach.launch import PracticeError

NAMES = ["smokes", "xhair", "strafe", "flashes", "spray", "peeks", "dm"]
PLAN = {"start_date": "2026-12-14", "pass_streak": 3, "day_minutes": [80, 40, 40, 40, 80, 130, 130],
        "cycle_weeks": [{"name": "Drill week", "drills_h": 9, "games_h": 0}],
        "drills": [{"id": n, "name": n, "minutes": 10, "target": 10, "higher": True, "weekly": {"weekday": k}}
                   for k, n in enumerate(NAMES)]}
WEEK = [date(2026, 12, 28) + timedelta(days=k) for k in range(7)]  # his week, 9 h: 80 40 40 40 80 130 130
ISO = [x.isoformat() for x in WEEK]
MON, TUE, WED, THU, FRI, SAT, SUN = ISO


class Wednesday(date):
    @classmethod
    def today(cls) -> date:
        return WEEK[2]


@pytest.fixture
def lock(monkeypatch: pytest.MonkeyPatch) -> dict:
    """His Wednesday: Monday's drill done, Rule DM played ahead, today and Thursday paid, 54 minutes of the week over
    what Friday to Sunday ask."""
    k = {"owed": {WED: 0, THU: 0, FRI: 60, SAT: 139, SUN: 138}, "left": 80 + 130 + 30 + 54,
         "played": {MON: {"smokes": 80}, WED: {"dm": 100}}}
    monkeypatch.setattr(catchup, "date", Wednesday)
    monkeypatch.setattr(catchup.today, "date", Wednesday)
    monkeypatch.setattr(gui_data, "plan", lambda: PLAN)
    monkeypatch.setattr(lockdays, "owed", lambda: k["owed"])
    monkeypatch.setattr(lockdays, "left", lambda: {WED: k["left"]})
    monkeypatch.setattr(history, "played", lambda: k["played"])
    return k


def refused(drill: str, day: str | None) -> str:
    with pytest.raises(PracticeError) as e:
        catchup.slot(drill, day)
    return e.value.code


def test_a_paid_today_starts_what_the_week_still_misses(lock: dict) -> None:
    assert catchup.slot("xhair", None) == (40, None)  # Tuesday's
    assert catchup.slot("strafe", WED) == (14, None)  # today's own: the rest of the 54
    assert refused("spray", None) == "paid"  # Friday's: played from its own day


def test_played_minutes_come_off_and_then_it_is_done(lock: dict) -> None:
    lock["played"][WED]["xhair"] = 25
    lock["left"] -= 25
    assert catchup.slot("xhair", None) == (15, None)
    lock["played"][WED] |= {"xhair": 40, "strafe": 14}
    lock["left"] = 80 + 130 + 30
    assert refused("xhair", None) == refused("strafe", None) == "paid"


def test_a_paid_coming_day_starts_only_what_the_week_still_wants_of_it(lock: dict) -> None:
    assert refused("flashes", THU) == "paid"
    assert catchup.slot("spray", FRI) == (80, FRI)  # not paid: as before
    lock["left"] += 26 + 9  # the rest of Wednesday's, then 9 of Thursday's
    assert catchup.slot("strafe", None) == (40, None)
    assert catchup.slot("flashes", THU) == (9, THU)
    assert refused("flashes", None) == "paid"  # for its day, not today


def test_a_day_still_owed_asks_its_own_drill_first(lock: dict) -> None:
    lock["owed"][WED] = 30
    lock["left"] = 40 + 80 + 130 + 30 + 40
    assert catchup.slot("strafe", None) == (40, None) and catchup.slot("xhair", None) == (40, None)
    lock["played"][WED]["strafe"] = 40  # its own done, 30 still owed: Tuesday's, no more than that
    lock["left"] -= 40
    assert catchup.slot("xhair", None) == (30, None)


def test_a_lock_that_cannot_say_leaves_the_plan(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lockdays, "owed", lambda: None)
    monkeypatch.setattr(catchup.today, "slot", lambda d, day: (50, day))
    assert catchup.slot("strafe", THU) == (50, THU)
