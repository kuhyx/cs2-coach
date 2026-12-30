"""coach.catchup: on a day the bank paid, the drills missed this week still start; nothing else does (kuhy, 2026-12-30:
"wth is with those missed drills on tuesday and wednesday, WHY WERE THEY NOT SHOWN AS TO BE DONE TODAY"; "if it is
ALREADY PAID Thursday ... WHY ... am I able to click on it")."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from coach import catchup, excused, gui_data, history, lockdays, phoneminutes, refill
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
    monkeypatch.setattr(gui_data, "plan", lambda: PLAN | {"excused": excused.load()})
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


def test_a_missed_drills_next_block_starts_by_itself_until_its_minutes_are_in(lock: dict) -> None:
    """kuhy, 2026-12-30: 13 of 38 minutes of Tuesday's drill, then "the drill did NOT automatically continue"."""
    a = {"drill": "xhair", "date": WED, "for": None, "server": None, "map": None, "block": [1, 3], "then": None}
    ev = {"cs2": True}
    lock["played"][WED]["xhair"] = 14
    lock["left"] -= 14
    assert refill.after(a, ev, lambda d: {"id": d}) == ["xhair", None, 26, []]
    lock["played"][WED]["xhair"] = 40
    lock["left"] -= 26
    assert catchup.minutes("xhair", None) == 0 and refill.again(a, ev, lambda d: {"id": d}) is None
    assert catchup.minutes("strafe", None) == 14  # today's own: what the week wants of it, not its day's 40


def test_a_drill_played_to_what_it_asked_stays_done_when_the_bank_pays_more_days(lock: dict) -> None:
    """kuhy, 2026-12-30: "I am pretty sure i did counter strafe": it asked 16 of its 39 minutes and he played them, then
    an hour of Friday's spray let the bank pay Friday, whose rest made Wednesday ask 23 more, and Friday read paid."""
    catchup.note("xhair", None)
    catchup.note("strafe", None)
    assert excused.load() == {WED: 26}  # Tuesday was asked in full, Wednesday 14 of its 40
    lock["played"][WED] |= {"xhair": 25, "strafe": 14}
    lock["left"] -= 39
    lock["played"][FRI] = {"spray": 53}
    lock["left"] -= 53
    lock["owed"][FRI] = 0
    assert refused("strafe", None) == "paid"
    assert catchup.slot("xhair", None) == (15, None)
    assert catchup.slot("spray", FRI) == (27, FRI)  # begun, not finished: its own rest is still its own
    assert refused("flashes", THU) == "paid"
    it = catchup.today.today(WEEK[2])["items"][0]
    assert (it["drill"], it["played"], it["full"], it["minutes"], it["drilled"]) == ("strafe", 14, 14, 0, True)


def test_a_start_ahead_notes_its_own_day_and_no_other(lock: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    catchup.note("spray", FRI)  # asked in full
    catchup.note("spray", None)  # no day of it up to today
    catchup.note("xhair", TUE)  # answered on the phone on a day gone by
    lock["left"] = 80 + 130 + 30
    assert excused.load() == {}
    catchup.note("flashes", THU)  # paid, nothing of it asked
    assert excused.load() == {THU: 40}
    monkeypatch.setattr(lockdays, "left", lambda: None)
    catchup.note("strafe", None)
    monkeypatch.setattr(lockdays, "owed", lambda: None)
    catchup.note("strafe", None)
    assert excused.load() == {THU: 40}


def test_the_phones_first_minute_of_a_drill_is_a_start_of_it(monkeypatch: pytest.MonkeyPatch) -> None:
    got: list = []
    monkeypatch.setattr(catchup, "note", lambda *a: got.append(a))
    monkeypatch.setattr(phoneminutes, "_pay", lambda *a: True)
    for k in range(8):  # 20 s each: two minutes and more
        phoneminutes.answer({"drill": "strafe", "right": True, "at": 1e9 + 20 * k, "s": 20}, 2e9)
    assert got == [("strafe", date.fromtimestamp(1e9).isoformat())]
