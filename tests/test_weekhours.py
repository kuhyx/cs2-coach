"""The week's drill hours he sets, the days' minutes they spread to, and a played-ahead day's swap
(kuhy, 2026-12-19: "6 or maybe 9 hrs of drilling this week"; "Trade ... TWICE on Tuesday and Wednesday")."""
from __future__ import annotations

from datetime import date, timedelta

from coach import today as T
from coach import weekhours as W


def drill(i: str, **o: object) -> dict:
    return {"id": i, "name": i, "minutes": 10, "target": 10, "higher": True} | o


DM = drill("dm", weekly={"weekday": 6, "minutes": 90})
PLAN = {"start_date": "2026-12-15", "pass_streak": 3, "games_h_until_gates": 1,
        "day_minutes": [50, 25, 25, 25, 50, 90, 90],
        "cycle_weeks": [{"name": "Drill week", "drills_h": 6, "games_h": 3}],
        "drills": [drill(x) for x in "abcdefgh"] + [DM]}
WEEK = [date(2026, 12, 15) + timedelta(days=k) for k in range(7)]  # Tue..Mon


def minutes(plan: dict) -> list[int]:
    return [T.pick(plan, [], d)[1] for d in WEEK]


def test_the_days_add_up_to_the_weeks_drill_hours() -> None:
    got = minutes(PLAN)  # 6 h + the 2 h the open gates cut from games: 8 h, Rule DM's 90' its own
    assert sum(got) == 480 and got[5] == 90 and got[4] == 132 and got[0] == 37
    assert W.drill_minutes(PLAN, [], WEEK[0]) == 480 and W.lock_minutes(PLAN, [], WEEK[0]) == 540


def test_his_hours_for_the_week_move_every_day() -> None:
    for h, total in ((6, 360), (9, 540), (1, 90)):
        plan = PLAN | {"week_drills_h": {"2026-12-15": h}}
        got = minutes(plan)
        assert sum(got) == total and got[5] == 90  # 1 h: Rule DM keeps its 90', the rest asks 0
        assert W.lock_minutes(plan, [], WEEK[3]) == total + 60
    assert minutes(PLAN | {"week_drills_h": {"2026-12-22": 9}}) == minutes(PLAN)  # another week's


def test_a_week_without_drill_hours_keeps_day_minutes() -> None:
    plan = PLAN | {"cycle_weeks": [{"name": "Drill week"}]}
    assert minutes(plan) == [25, 25, 25, 50, 90, 90, 50]
    assert W.lock_minutes(plan, [], WEEK[0]) is None
    assert W.spread([0, 0], 30) == [0, 0]


def test_a_day_played_ahead_swaps_with_the_turn_it_took() -> None:
    plan = PLAN | {"drills": [drill(x) for x in "abcdefgh"]}  # 8 drills over 7 rotation days
    days = [date(2026, 12, 21) + timedelta(days=k) for k in range(4)]
    before = [T.pick(plan, [], d)[0]["id"] for d in days]
    nxt = before[1]
    ahead = [{"drill": nxt, "date": "2026-12-19", "for": "2026-12-21", "value": 0}]
    after = [T.pick(plan, ahead, d)[0]["id"] for d in days]
    assert after == [nxt, before[0], *before[2:]]  # no drill twice, none dropped
    own = [{"drill": before[0], "date": "2026-12-19", "for": "2026-12-21", "value": 0},
           {"drill": "zz", "date": "2026-12-19", "for": "2026-12-22", "value": 0}]
    assert [T.pick(plan, own, d)[0]["id"] for d in days] == before  # its own turn played: no swap


def test_hours_set_mid_week_change_only_that_day_on() -> None:
    before = minutes(PLAN)  # Sat 19 Dec: Tue..Fri already asked theirs
    for h, total in ((9, 540), (6, 360)):
        plan = PLAN | {"week_drills_h": {"2026-12-15": {"h": h, "from": "2026-12-19"}}}
        got = minutes(plan)
        assert got[:4] == before[:4] and sum(got) == total and got[5] == 90
    plan = PLAN | {"week_drills_h": {"2026-12-15": {"h": 1, "from": "2026-12-19"}}}
    assert minutes(plan)[:4] == before[:4] and minutes(plan)[4:] == [0, 90, 0]  # less than what's behind him
    assert W.setting(PLAN | {"week_drills_h": {"2026-12-15": {"h": 7, "from": "2026-12-01"}}}, WEEK[2]) == (7.0, "2026-12-15")
    assert W.setting(PLAN | {"week_drills_h": {"2026-12-15": 7}}, WEEK[2]) == (7.0, "2026-12-15")
    bare = PLAN | {"cycle_weeks": [{"name": "Drill week"}], "week_drills_h": {"2026-12-15": {"h": 9, "from": "2026-12-19"}}}
    assert sum(minutes(bare)) == 540 and W.lock_minutes(bare, [], WEEK[0], mine=False) is None
