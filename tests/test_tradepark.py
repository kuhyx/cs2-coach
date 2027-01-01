"""The trade drill's cap on one spot's share of a lap (review 1797609737): coach.tradepark, its rule as Model.Park.cs."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import history
from coach import tradedrill as T
from coach import tradelap as L
from coach import tradepark as P


def rep(spot: int, traded: bool, lap: int, run: int = 1, parked: bool = False) -> dict:
    return {"spot": spot, "result": "traded" if traded else "lost", "traded": traded, "stage": 1, "lap": lap,
            "run": run, "parked": parked}


# spot 2 parked after 3 reps (its block cut short at none: 3 tries), lap 2 opens with it
LAP1 = [rep(1, True, 1), rep(2, False, 1), rep(2, False, 1, 2), rep(2, False, 1, 3), rep(1, True, 1)]
GOOD = [*LAP1, rep(2, True, 2, parked=True), rep(2, True, 2), rep(2, True, 3), {"event": "timeup", "lap": 3}]


class ParkTest(unittest.TestCase):
    def test_a_spot_gets_8_reps_a_lap(self) -> None:
        self.assertEqual((P.PARK_REPS, P.TEST_PARK), (8, 3))
        self.assertIn("parked", T.TEST_FIELDS)

    def test_capped_marks_the_spots_last_rep_of_a_lap(self) -> None:
        self.assertEqual(P.capped(LAP1, 3), [False, False, False, True, False])
        self.assertEqual(P.capped([rep(1, False, 1), rep(1, False, 2)], 2), [False, False])  # a new lap counts again

    def test_checks(self) -> None:
        self.assertTrue(dict(P.checks(GOOD))[P.CHECK])
        self.assertTrue(dict(L.checks(GOOD))[L.CAME] and dict(L.checks(GOOD))[L.RUNS])
        bad = [
            [],
            LAP1,  # none came back parked
            [*LAP1, rep(2, False, 1, 1), rep(2, True, 2, parked=True)],  # a 4th rep in lap 1
            [*LAP1, rep(1, True, 2), rep(2, True, 2, parked=True)],  # lap 2 did not open with it
            [*LAP1, rep(2, True, 2, parked=True), rep(2, True, 2, parked=True)],  # not its first row back
            [rep(1, True, 1), rep(2, False, 1), rep(2, True, 2, parked=True)],  # 1 rep: not parked
        ]
        for rows in bad:
            self.assertFalse(dict(P.checks(rows))[P.CHECK], rows)

    def test_laps_take_parked_spots_first(self) -> None:
        # a parked spot opens the next lap even when it is not under 60 % (spot 1: 2 of 2), the weak one after it
        lap1 = [rep(2, False, 1), rep(1, True, 1), rep(1, True, 1)]
        rows = [*lap1, rep(1, True, 2, parked=True), rep(2, True, 2), rep(2, True, 2), rep(1, True, 2), rep(1, True, 2),
                rep(1, True, 3)]
        self.assertTrue(dict(L.checks(rows))[L.CAME])
        weak_first = [*lap1, rep(2, True, 2), rep(1, True, 2, parked=True), rep(1, True, 3)]
        self.assertFalse(dict(L.checks(weak_first))[L.CAME])  # the lap opened with the weak one, not the parked one
        # a lap 2 spot short of 2 in a row is over only if parked
        short = [*LAP1, rep(2, True, 2, parked=True), rep(2, False, 2), rep(2, True, 2, 2)]
        self.assertFalse(dict(L.checks([*short, rep(2, True, 3)]))[L.RUNS])
        self.assertTrue(dict(L.checks([*short, rep(2, True, 3, parked=True)]))[L.RUNS])

    def test_session_ends_before_a_parked_spot_came_back(self) -> None:
        # both spots parked in lap 1 and again in lap 2 (3 reps each, never 2 in a row); lap 3 opens with spot 1 and
        # the self-test ends after its rep, so spot 2 never logs its row back
        lap1 = [rep(s, False, 1, n) for s in (1, 2) for n in (1, 2, 3)]
        lap2 = [x for s in (1, 2) for x in (rep(s, True, 2, parked=True), rep(s, False, 2), rep(s, True, 2))]
        cut = [*lap1, *lap2, rep(1, True, 3, parked=True), {"event": "timeup", "lap": 3}]
        self.assertTrue(all(dict(L.checks(cut, P.TEST_PARK)).values()))
        self.assertTrue(dict(P.checks(cut))[P.CHECK])
        self.assertFalse(dict(L.checks(cut))[L.RUNS])  # without the cap only a row back shows a park
        over = [*lap1, *lap2, rep(2, False, 2), rep(1, True, 3, parked=True)]  # a 4th rep of spot 2 in lap 2
        back = [*lap1, *lap2, rep(1, True, 3, parked=True), rep(2, True, 3)]  # spot 2 came back unparked
        short = [*lap1, *lap2[:5], rep(1, True, 3, parked=True)]  # spot 2 left lap 2 after 2 reps, not cleared
        for rows in (over, back, short):
            self.assertFalse(dict(L.checks(rows, P.TEST_PARK))[L.RUNS], rows)

    def test_blocks_stop_at_the_cap(self) -> None:
        cut = [rep(1, False, 1), rep(1, False, 1, 2), rep(2, True, 1)]  # the 2nd miss parked spot 1
        self.assertTrue(P.blocks(cut, park=2))
        self.assertFalse(P.blocks(cut))  # under the cap the block goes on

    def test_blocks_repeat_a_slow_kill(self) -> None:
        slow = rep(1, True, 3) | {"slow": True, "streak": 1}  # coach.trademaster
        self.assertTrue(P.blocks([slow, rep(1, True, 3, 2), rep(2, True, 3)]))
        self.assertFalse(P.blocks([slow, rep(2, True, 3)]))
        self.assertFalse(P.blocks([rep(1, True, 3), rep(1, True, 3, 2)]))  # a trade in time moves on
        self.assertFalse(P.blocks([slow | {"streak": 2}, rep(1, True, 3, 2)]))  # it cleared the spot: no repeat

    def test_blocks_repeat_a_slow_kill_once_a_lap(self) -> None:
        slow = rep(1, True, 3) | {"slow": True, "streak": 1}
        once = [rep(1, False, 3), slow | {"run": 2}, rep(1, False, 3, 3), rep(2, True, 3), slow]
        self.assertTrue(P.blocks([*once, rep(2, True, 3)]))  # slow there again this lap: on to the next spot
        self.assertFalse(P.blocks([*once, rep(1, True, 3, 2)]))
        self.assertTrue(P.blocks([*once, slow | {"lap": 4}, rep(1, True, 4, 2)]))  # a new lap: once more

    def test_a_filler_is_no_rep_of_the_cap(self) -> None:
        fill = rep(1, True, 1) | {"filler": True}
        self.assertEqual(P.capped([rep(1, True, 1), fill, rep(1, True, 1)], 2), [False, False, True])
        self.assertTrue(dict(P.checks([*LAP1, fill, fill, rep(2, True, 2, parked=True)]))[P.CHECK])
        # a slow kill at a cleared spot brings no repeat
        self.assertTrue(P.blocks([rep(1, False, 1), rep(1, True, 1, 2), fill | {"slow": True}, rep(2, True, 1)]))


def listed(spot: int, lap: int, spots: list[int], run: int = 1, **kw: object) -> dict:
    return rep(spot, True, lap, run) | {"lap_spots": spots} | kw


FIVE = [listed(s, 1, [1, 2, 3, 4, 5]) for s in (1, 2, 3, 4, 5)]
FOUR = [1, 2, 3, 4]


class AloneTest(unittest.TestCase):
    def test_a_parked_spot_never_fills_a_lap_alone(self) -> None:
        back = listed(2, 2, FOUR, parked=True)
        good = [*FIVE, back, listed(1, 2, FOUR, filler=True), listed(2, 2, FOUR), listed(2, 2, FOUR, 2)]  # a miss repeat
        self.assertTrue(dict(P.checks(good))[P.ALONE])
        gone = listed(2, 2, FOUR, rests={})
        bad = {
            "no later lap": FIVE,
            "no lap_spots": [*FIVE, rep(2, True, 2)],
            "a lap of one": [*FIVE, listed(2, 2, [2], parked=True)],
            "twice in a row": [*FIVE, back, listed(2, 2, FOUR)],
            "a rested one again": [*FIVE, gone, listed(1, 2, FOUR), listed(2, 2, FOUR)],
        }
        for name, rows in bad.items():
            self.assertFalse(P.alone(rows), name)
        self.assertTrue(P.alone([*FIVE, back, listed(2, 2, FOUR) | {"scaffold": True}, listed(2, 2, FOUR)]))  # P250 reps
        # it rested mid-lap (that lap listed it); the next lap holds 4 others
        after = [*FIVE, gone, listed(1, 2, FOUR)]
        self.assertTrue(P.alone([*after, listed(1, 3, [1, 3, 4, 5])]))
        self.assertFalse(P.alone([*after, listed(1, 3, [1, 3, 4])]))


LONG, SITE = "Mate down at Long Doors", "Mate down at Bombsite A"
SPOTS = [{"label": LONG, "me": {"pos": [1, 2, 3]}, "killer": {"pos": [4, 5, 6]}},
         {"label": SITE, "me": {"pos": [7, 8, 9]}, "killer": {"pos": [1, 1, 1]}}]
RESTS = rep(2, False, 2) | {"label": SITE, "rests": {"me": [7.0, 8.0, 9.04], "killer": [1.0, 1.0, 1.0]}}


def past(*rows: dict, mp: str = "de_dust2", drill: str = "trade") -> dict:
    return {"drill": drill, "map": mp, "rows": list(rows)}


class RestedTest(unittest.TestCase):
    def test_the_newest_trade_session_of_the_map_with_a_rep(self) -> None:
        h = [past(RESTS), past(rep(1, True, 1), mp="de_mirage"), past({"event": "ready"}), past(rep(1, True, 1), drill="peeks")]
        self.assertEqual(len(P.rested("de_dust2", h)), 1)
        self.assertEqual(P.rested("de_dust2", [*h, past(rep(1, True, 1))]), set())  # a newer one rested none
        self.assertEqual(P.rested("de_dust2", []), set())

    def test_the_next_session_opens_with_it(self) -> None:
        body, plan = {"spots": SPOTS}, {"out_of_reach": ["Under A"]}
        with mock.patch.object(history, "load", return_value=[past(RESTS)]) as load:
            got = P.opening("de_dust2", body, 0, plan, None)
            self.assertEqual((got["start_spot"], got["plan"]), (2, plan | {"first": ["Bombsite A"]}))
            crash = P.opening("de_dust2", body, 1, {}, None)  # a crash's spot wins
            self.assertEqual((crash["start_spot"], "plan" in crash), (1, False))
            self.assertEqual(P.opening("de_nuke", body, 0, {}, None), body)  # another map
            load.reset_mock()
            self.assertEqual(P.opening("de_dust2", body, 0, {}, []), body)  # a test's rows: his history not read
            load.assert_not_called()


if __name__ == "__main__":
    unittest.main()
