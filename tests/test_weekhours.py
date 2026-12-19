"""The week's drill hours he sets, the days' minutes they spread to, and a played-ahead day's swap
(kuhy, 2026-12-19: "6 or maybe 9 hrs of drilling this week"; "Trade ... TWICE on Tuesday and Wednesday")."""
from __future__ import annotations

from datetime import date, timedelta

from coach import today as T
from coach import weekhours as W


def drill(i: str, **o: object) -> dict:
    return {"id": i, "name": i, "minutes": 10, "target": 10, "higher": True} | o


DM = drill("dm", weekly={"weekday": 6, "minutes": 90})
PLAN = {"start_date": "2026-12-14", "pass_streak": 3, "games_h_until_gates": 1,
        "day_minutes": [50, 25, 25, 25, 50, 90, 90],
        "cycle_weeks": [{"name": "Drill week", "drills_h": 6, "games_h": 3}],
        "drills": [drill(x) for x in "abcdefgh"] + [DM]}
WEEK = [date(2026, 12, 14) + timedelta(days=k) for k in range(7)]  # Mon..Sun


def minutes(plan: dict) -> list[int]:
    return [T.pick(plan, [], d)[1] for d in WEEK]


def test_the_days_add_up_to_the_weeks_drill_hours() -> None:
    got = minutes(PLAN)  # 6 h + the 2 h the open gates cut from games: 8 h, Rule DM's 90' its own
    assert sum(got) == 480 and got[6] == 90 and got[5] == 132 and got[1] == 36
    assert W.drill_minutes(PLAN, [], WEEK[0]) == 480 and W.lock_minutes(PLAN, [], WEEK[0]) == 540


def test_his_hours_for_the_week_move_every_day() -> None:
    for h, total in ((6, 360), (9, 540), (1, 90)):
        plan = PLAN | {"week_drills_h": {"2026-12-14": h}}
        got = minutes(plan)
        assert sum(got) == total and got[6] == 90  # 1 h: Rule DM keeps its 90', the rest asks 0
        assert W.lock_minutes(plan, [], WEEK[3]) == total + 60
    assert minutes(PLAN | {"week_drills_h": {"2026-12-21": 9}}) == minutes(PLAN)  # another week's


def test_a_week_without_drill_hours_keeps_day_minutes() -> None:
    plan = PLAN | {"cycle_weeks": [{"name": "Drill week"}]}
    assert minutes(plan) == [50, 25, 25, 25, 50, 90, 90]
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
    before = minutes(PLAN)  # Sat 19 Dec: Mon..Fri already asked theirs
    for h, total in ((9, 540), (6, 360)):
        plan = PLAN | {"week_drills_h": {"2026-12-14": {"h": h, "from": "2026-12-19"}}}
        got = minutes(plan)
        assert got[:5] == before[:5] and sum(got) == total and got[6] == 90
    plan = PLAN | {"week_drills_h": {"2026-12-14": {"h": 1, "from": "2026-12-19"}}}
    assert minutes(plan)[:5] == before[:5] and minutes(plan)[5:] == [0, 90]  # less than what's behind him
    assert W.setting(PLAN | {"week_drills_h": {"2026-12-14": {"h": 7, "from": "2026-12-01"}}}, WEEK[2]) == (7.0, "2026-12-14")
    assert W.setting(PLAN | {"week_drills_h": {"2026-12-14": 7}}, WEEK[2]) == (7.0, "2026-12-14")
    bare = PLAN | {"cycle_weeks": [{"name": "Drill week"}], "week_drills_h": {"2026-12-14": {"h": 9, "from": "2026-12-19"}}}
    assert sum(minutes(bare)) == 540 and W.lock_minutes(bare, [], WEEK[0], mine=False) is None


def test_the_week_runs_monday_to_sunday_whatever_day_the_plan_starts() -> None:
    """kuhy, 2026-12-19: "the week should start from monday and finish at sunday ... If I started it on
    ... Tuesday count monday as if it was done"."""
    plan = PLAN | {"start_date": "2026-12-15"}  # a Tuesday
    assert W.week_start(plan, date(2026, 12, 20)) == W.week_start(plan, date(2026, 12, 14)) == WEEK[0]
    assert W.week_start(plan, date(2026, 12, 21)) == date(2026, 12, 21)
    assert T.pick(plan, [], WEEK[0]) is None  # before the plan: no drill
    assert [T.day_minutes(plan, [], d) for d in WEEK[:6]] == minutes(PLAN)[:6]  # each keeps its share; Monday's is done
    assert T.week_target(plan, [], WEEK[3]) == 480 - 74 and T.week_target(PLAN, [], WEEK[3]) == 480
    # the card keeps the week's own 8 h and counts Monday's 74' as played (kuhy, 2026-12-19: "why did
    # you move this drill week drills cap to 6.8 hours? ... why do those caps not sum up to 10hrs?")
    assert (T.week_credit(plan, [], WEEK[3]), T.week_credit(PLAN, [], WEEK[3])) == (74, 0)
    assert W.week(plan, WEEK[0])["started"] is False and W.week(plan, WEEK[1])["started"] is True
    games = plan | {"cycle_weeks": [{"name": "Drill week", "drills_h": 6, "games_h": 3}, {"name": "Game week"}]}
    assert (W.week(games, WEEK[6])["index"], W.week(games, date(2026, 12, 21))["index"]) == (0, 1)
    assert T.week_target(plan | {"cycle_weeks": [{"name": "Drill week"}]}, [], WEEK[3]) is None


def test_the_days_left_never_ask_more_than_the_week_still_misses() -> None:
    """kuhy, 2026-12-19: "I have 7.3/8 hr done so I am missing ... 42 minutes in total ... tomorrow play
    ahead shows 0 minutes left": the days from today on ask the week's missing minutes, no more."""
    sat, sun, fri = WEEK[5], WEEK[6], WEEK[4]
    played = {"2026-12-14": {"zz": 300, "match": 60}, "2026-12-19": {T.pick(PLAN, [], sat)[0]["id"]: 20}}
    it = T.items(PLAN, [], sat, played=played, now=sat)[0]
    assert (it["minutes"], it["played"], it["full"]) == (480 - 320 - 90, 20, 132)  # Sunday's 90' first
    assert T.items(PLAN, [], sun, played=played, now=sat)[0]["minutes"] == 90  # Rule DM is never cut
    played["2026-12-14"]["zz"] = 400
    assert T.items(PLAN, [], sat, played=played, now=sat)[0] | {} == T.items(PLAN, [], sat, played=played)[0]
    got = T.items(PLAN, [], sat, played=played, now=fri)[0]  # from Friday on: Friday's 74' come first
    assert got["minutes"] == 0 and got["drilled"] and got["done"]
    assert T.items(PLAN, [], fri, played=played, now=sat)[0]["minutes"] == 74  # a day behind him: as it was
