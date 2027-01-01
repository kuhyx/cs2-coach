"""The trade drill's laps of weak spots (review 1797609176): coach.tradelap, its rule as Model.Lap.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradelap as L


def rep(spot: int, traded: bool, lap: int | None = None, stage: int = 1) -> dict:
    r = {"spot": spot, "result": "traded" if traded else "lost", "traded": traded, "stage": stage}
    return r | ({"lap": lap} if lap else {})


LAP1 = [rep(1, True, 1, 0), rep(2, False, 1, 0), rep(2, False, 1, 0), rep(2, True, 1, 0), rep(1, True, 1), rep(2, True, 1)]
LAP2 = [rep(2, True, 2), rep(2, False, 2), rep(2, True, 2), rep(2, True, 2)]
GOOD = [*LAP1, {"event": "late_kill", "lap": 1}, *LAP2, rep(1, True, 3), {"event": "timeup", "lap": 3}]


def sight(spot: int, traded: bool, lap: int = 1, los: bool | None = True, stage: int = 1) -> dict:
    return rep(spot, traded, lap, stage) | {"los_from_start": los}


# Spot 1 stands (the killer in sight from its start) and is traded 3 times, spot 2 needs a swing.
CLEAN = [sight(1, True), sight(1, True), sight(1, True), sight(2, True, los=False), sight(2, True, los=False),
         sight(2, True, los=False)]


class LapTest(unittest.TestCase):
    def test_weak_spots_under_60_pct(self) -> None:
        self.assertEqual(L.weak(LAP1), {2})  # 2 of 4
        self.assertEqual(L.weak(LAP1 + LAP2), set())  # 5 of 8: none, so every spot
        self.assertEqual(L.weak(LAP1, pct=101), {1, 2})

    def test_score_per_lap(self) -> None:
        got = L.score([*LAP1[:5], rep(2, False), *LAP2[:2]])
        self.assertEqual(got, [{"lap": 1, "reps": 6, "full_reps": 2, "traded": 1, "traded_pct": 50.0},
                               {"lap": 2, "reps": 2, "full_reps": 2, "traded": 1, "traded_pct": 50.0}])
        self.assertIsNone(L.score([rep(1, True, 1, 0)])[0]["traded_pct"])  # no full-speed rep
        self.assertEqual(T.score(GOOD)["laps"][2]["traded_pct"], 100.0)

    def test_a_slow_kill_counts_for_the_run(self) -> None:
        lap2 = [rep(2, True, 2), rep(2, True, 2) | {"slow": True}]  # coach.trademaster: a trade like any other
        self.assertTrue(dict(L.checks([*LAP1, *lap2, rep(1, True, 3)]))[L.RUNS])  # 2 in a row: lap 2 over
        self.assertFalse(dict(L.checks([*LAP1, *lap2, rep(2, True, 2), rep(1, True, 3)]))[L.RUNS])  # played on

    def test_session_gives_the_lap_rule(self) -> None:
        self.assertIn("lap", T.TEST_FIELDS)

    def test_checks(self) -> None:
        self.assertTrue(all(dict(L.checks(GOOD)).values()))
        self.assertFalse(any(dict(L.checks([])).values()))
        bad = {
            L.CAME: [*LAP1, rep(1, True, 2), rep(1, True, 2), rep(1, True, 3)],  # lap 2 a spot not weak
            L.ONE: [*LAP1, rep(2, True, 2), rep(1, True, 3)],  # one trade cleared it
            L.BROKE: [*LAP1, *LAP2[:1], *LAP2[2:], rep(1, True, 3)],
            L.RUNS: [*LAP1, *LAP2, rep(2, True, 2), rep(1, True, 3)],  # played on after 2 in a row
            L.ENDED: [*LAP1, {"event": "complete", "lap": 1}],
        }
        for name, rows in bad.items():
            self.assertFalse(dict(L.checks(rows))[name], name)
        self.assertFalse(dict(L.checks([*LAP1, rep(2, True), {"event": "timeup", "lap": 1}]))[L.ENDED])  # no lap logged
        self.assertFalse(dict(L.checks([*LAP1, *LAP2[:2], rep(1, True, 3)]))[L.RUNS])  # lap 2 over, its spot not cleared

    def test_a_clean_standing_spot(self) -> None:
        self.assertEqual(L.standing([*CLEAN, sight(3, True, los=None)]), {1})
        self.assertEqual(L.clean(CLEAN), {1, 2})
        self.assertEqual(L.clean(CLEAN[1:3]), set())  # two in a row
        self.assertEqual(L.clean([*CLEAN[:3], sight(1, False)]), set())  # a miss starts the run again
        self.assertEqual(L.clean([*CLEAN[:2], sight(1, True, stage=0)]), set())  # a slowed killer's trade not counted,
        self.assertEqual(L.clean([*CLEAN[:2], sight(1, True, stage=0), sight(1, True, 2)]), {1})  # nor breaks the run

    def test_it_comes_back_every_third_lap(self) -> None:
        self.assertEqual([L.held(CLEAN, k) for k in (2, 3, 4, 5, 6)], [{1}, set(), {1}, {1}, set()])

    def test_checks_hold_a_clean_standing_spot(self) -> None:
        lap2 = [sight(2, True, 2, los=False), sight(2, True, 2, los=False)]
        lap3 = [sight(1, True, 3), sight(1, True, 3), sight(2, True, 3, los=False)]
        end = {"event": "timeup", "lap": 3}
        self.assertTrue(dict(L.checks([*CLEAN, *lap2, *lap3, end]))[L.CAME])
        both = [sight(1, True, 2), sight(1, True, 2), *lap2]
        self.assertFalse(dict(L.checks([*CLEAN, *both, *lap3, end]))[L.CAME])  # served in lap 2
        weak = [*CLEAN, *[sight(2, False, los=False)] * 3]  # spot 2 under 60 %
        parked = [sight(1, True, 2) | {"parked": True}, sight(1, True, 2), *lap2]  # parked in lap 1: never held
        self.assertTrue(dict(L.checks([*weak, *parked, *lap3, end]))[L.CAME])
        alone = [r for r in CLEAN if r["spot"] == 1]  # every spot clean: the lap holds none
        again = [sight(1, True, 2), sight(1, True, 2), sight(1, True, 3)]
        self.assertTrue(dict(L.checks([*alone, *again, end]))[L.CAME])

    def test_a_short_lap_is_filled_by_the_lowest_trade_pct(self) -> None:
        reps = [rep(s, t) for s, t in ((1, True), (2, False), (3, True), (3, False), (4, False), (4, True), (5, True))]
        self.assertEqual(L.filled({2}, reps, {1, 2, 3, 4, 5}), {1, 2, 3, 4})  # 50 %, 50 %, then the nearer of 100 %
        self.assertEqual(L.filled({1}, reps, {1, 2, 6}), {1, 2, 6})  # all there are, one never tried
        self.assertEqual(L.filled({1, 2, 3, 5}, reps, {1, 2, 3, 4, 5}), {1, 2, 3, 5})  # long enough

    def test_checks_replay_the_fill(self) -> None:
        def lap(k: int, spots: list[int], listed: list[int]) -> list[dict]:
            return [rep(s, True, k) | {"lap_spots": listed} for s in spots]
        five = [1, 2, 3, 4, 5]
        lap1 = [rep(2, False, 1), *lap(1, five, five)]  # spot 2 alone is under 60 %
        four = [1, 2, 3, 4]
        two = [1, 1, 2, 2, 3, 3, 4, 4]
        end = [*lap(3, [1], five), {"event": "timeup", "lap": 3}]
        got = dict(L.checks([*lap1, *lap(2, two, four), *end]))
        self.assertTrue(got[L.CAME] and got[L.RUNS])
        for listed in ([2], [1, 2, 3, 5]):
            self.assertFalse(dict(L.checks([*lap1, *lap(2, two, listed), *end]))[L.CAME], listed)
        # a cleared spot again only as a filler, and a filler only on a cleared one
        fill = rep(1, True, 2) | {"lap_spots": four, "filler": True}
        self.assertTrue(dict(L.checks([*lap1, *lap(2, two, four), fill, *end]))[L.RUNS])
        self.assertFalse(dict(L.checks([*lap1, fill, *lap(2, two, four), *end]))[L.RUNS])
        # a spot that rested in lap 2 is over uncleared, and in no later lap
        gone = rep(2, False, 2) | {"lap_spots": four, "rests": {}}
        rest = [*lap1, *lap(2, [1, 1, 3, 3, 4, 4], four), gone, *lap(3, [1, 1, 3, 3, 4, 4, 5, 5], [1, 3, 4, 5]),
                *lap(4, [1], [1, 3, 4, 5]), {"event": "timeup", "lap": 4}]
        got = dict(L.checks(rest))
        self.assertTrue(got[L.CAME] and got[L.RUNS])

    def test_a_parked_spot_just_played_waits_one_rep(self) -> None:
        def then(k: int, spot: int, **kw: object) -> dict:
            return rep(spot, True, k) | {"lap_spots": [1, 2]} | kw
        lap1 = [rep(1, True, 1), *[rep(2, False, 1)] * 3]
        one, two, back, tail = then(2, 1), then(2, 2), then(2, 2, parked=True), then(3, 1)
        self.assertTrue(dict(L.checks([*lap1, one, back, one, two, tail]))[L.CAME])
        self.assertFalse(dict(L.checks([*lap1, one, two, one, back, tail]))[L.CAME])  # not the second rep
        # the lap's nearest spot just played waits too, parked or not
        last = [*lap1[1:], rep(1, True, 1)]
        self.assertTrue(dict(L.checks([*last, then(2, 2), then(2, 1), then(2, 2), then(2, 1), tail]))[L.CAME])

if __name__ == "__main__":
    unittest.main()
