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


def test_deal_gives_out_exactly_the_locks_count() -> None:
    """kuhy, 2026-12-30: "thats 323 minutes ... but 8.6 - 1.9 is 6.7 (!!!)": the days ahead and the week
    card both read the lock's 339."""
    days = [("thu", 38, False), ("fri", 76, False), ("sat", 124, False), ("sun", 85, False)]
    assert W.deal(days, 339, True) == {"thu": 38, "fri": 76, "sat": 124, "sun": 101}  # over: the last day's
    assert W.deal(days, 339, False)["sun"] == 85  # the plan's own count: no day over its need
    assert W.deal(days, 100, True) == {"thu": 38, "fri": 62, "sat": 0, "sun": 0}
    own = [("sat", 100, False), ("sun", 90, True)]  # Rule DM's own 90' first, never cut nor raised
    assert W.deal(own, 150, True) == {"sat": 60, "sun": 90} and W.deal(own, 40, True) == {"sat": 0, "sun": 90}
    assert W.deal([*own[:1], ("sun", 0, False)], 130, True) == {"sat": 130, "sun": 0}  # a day drilled takes none
    assert W.deal([("sun", 0, False)], 9, True) == {"sun": 0} and W.deal([], 9, True) == {}


def missed_on(plan: dict, played: dict, now: date, owed: dict, left: int) -> dict[str, int]:
    filled = {x: (m, p, False) for x, (_, m, _, p) in T._fill(plan, [], now, played).items()}
    return {x: m for x, m in W.week_asks(filled, now, left, owed)[1].items() if m}


def test_the_days_ahead_add_up_to_what_the_lock_still_wants() -> None:
    """The open days and what was missed on the others (Wednesday: its bank paid it) make up the lock's drills_left."""
    plan = PLAN | {"drills": [drill(x) for x in "abcdefgh"]}
    wed, iso = WEEK[2], [d.isoformat() for d in WEEK]
    owed = dict.fromkeys(iso[3:], 50) | {iso[2]: 0}  # Wednesday: paid by the bank
    for left in (333, 200, 10):
        got = {d: T.items(plan, [], d, owed, now=wed, left={iso[2]: left})[0] for d in WEEK[2:]}
        gone = missed_on(plan, {}, wed, owed, left)
        assert got[wed]["done"] and sum(i["minutes"] for d, i in got.items() if d != wed) + sum(gone.values()) == left
        assert not any(i["done"] for d, i in got.items() if d != wed)
    monday = date(2026, 12, 21)  # next week's days read its own Monday's count
    nxt = [T.items(plan, [], monday + timedelta(days=k), {}, now=wed, left={iso[2]: 1, monday.isoformat(): 321})[0]
           for k in range(7)]
    assert sum(i["minutes"] for i in nxt) == 321


def test_what_the_lock_wants_over_the_open_days_is_the_drills_missed() -> None:
    """kuhy, 2026-12-30: "sunday ... 77' minutes of rule deathmatch (why? ...) even though I ALREADY did 101": 23 of
    them were Sunday's, 54 the drills not done on Tuesday and Wednesday, which his Rule DM minutes had paid."""
    assert W.missed([("tue", 38), ("wed", 39), ("thu", 38)], 54) == {"tue": 38, "wed": 16, "thu": 0}
    assert W.missed([("tue", 38)], -5) == {"tue": 0} and W.missed([], 9) == {}
    mon, tue, wed, thu, fri, sat, sun = WEEK
    filled = {mon: (76, 76, False), tue: (38, 0, False), wed: (39, 0, False), thu: (38, 0, False),
              fri: (76, 0, False), sat: (124, 0, False), sun: (124, 101, False)}
    owed = {wed.isoformat(): 0, thu.isoformat(): 0, fri.isoformat(): 60, sat.isoformat(): 139, sun.isoformat(): 138}
    asks, gone = W.week_asks(filled, wed, 277, owed)
    assert list(asks.values()) == [76, 124, 23] and list(gone.values()) == [0, 38, 16, 0]
    asks, gone = W.week_asks(filled, wed, 400, owed)  # more than the whole week misses: the last day's, as before
    assert sum(asks.values()) + sum(gone.values()) == 400 and asks[sun.isoformat()] == 23 + 400 - 338
    assert W.week_asks(filled, sun, 20, None) == ({sun.isoformat(): 20}, {})  # no lock to ask: nothing is missed


def test_a_begun_drill_keeps_its_rest_and_a_day_done_in_full_never_grows() -> None:
    """His Wednesday evening, 2026-12-30: 36 minutes over the open days, Friday 53 of 76 played and paid by the bank."""
    mon, tue, wed, thu, fri, sat, sun = WEEK
    plan = {"excused": {wed.isoformat(): 23}}
    assert [W.excuse(plan, wed, 39, p) for p in (0, 2, 16, 20)] == [39, 16, 16, 20]
    assert W.excuse(plan, thu, 38, 5) == W.excuse({}, wed, 38, 5) == 38
    filled = {mon: (76, 76, False), tue: (38, 25, False), wed: (16, 16, False), thu: (38, 0, False),
              fri: (76, 53, False), sat: (124, 0, False), sun: (124, 101, False)}
    owed = {wed.isoformat(): 0, thu.isoformat(): 0, fri.isoformat(): 0, sat.isoformat(): 105, sun.isoformat(): 138}
    asks, gone = W.week_asks(filled, wed, 183, owed)
    assert list(asks.values()) == [124, 23]
    assert gone == {x.isoformat(): m for x, m in ((mon, 0), (tue, 13), (wed, 0), (thu, 0), (fri, 23))}
    assert list(gone) == [x.isoformat() for x in WEEK[:5]]


def test_today_drilled_with_the_lock_still_wanting_minutes_is_the_drill_missed() -> None:
    plan = PLAN | {"drills": [drill(x) for x in "abcdefgh"]}
    tue, wed, iso = WEEK[1], WEEK[2], WEEK[2].isoformat()
    ids = [T.pick(plan, [], d)[0]["id"] for d in WEEK]
    full = [T.pick(plan, [], d)[1] for d in WEEK]
    played = {WEEK[0].isoformat(): {ids[0]: full[0]}, iso: {ids[2]: full[2]}}
    rest = sum(full[3:])

    def on(day: date, owed: int, over: int, extra: int = 0) -> dict:
        mine = played | {iso: played[iso] | {ids[1]: extra}}
        return T.items(plan, [], day, {iso: owed}, mine, wed, {iso: rest + over})[0]
    it = on(wed, 30, 20)  # Tuesday's drill, what the week still wants of it
    assert (it["drill"], it["minutes"], it["played"], it["full"]) == (ids[1], 20, 0, full[1])
    assert not it["drilled"] and not it["done"] and it["owed"] == 30
    assert on(wed, 5, 20)["minutes"] == 5  # never more than the lock wants today
    it = on(wed, 30, 12, 8)
    assert (it["drill"], it["minutes"], it["played"]) == (ids[1], 12, 8)
    for it in (on(wed, 0, 20), on(wed, 30, 0)):  # paid: no other drill; nothing missed: only a match pays the rest
        assert it["drill"] == ids[2] and it["drilled"]
    assert on(tue, 30, 20)["drill"] == ids[1] and on(WEEK[3], 30, 20)["drill"] == ids[3]
