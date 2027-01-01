"""The trade drill's tighter window on mastered spots (review 1797865499): coach.trademaster, its rule as Model.Master.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import trademaster as M
from coach.paths import ROOT


def rep(spot: int, secs: float, lap: int = 1, run: int = 1, window: float | None = None, slow: bool = False,
        traded: bool = True, stage: int = 1) -> dict:
    return {"spot": spot, "result": "traded" if traded else "missed_late", "traded": traded, "secs": secs, "lap": lap,
            "run": run, "stage": stage, "window_s": window, "slow": slow}


# lap 3 on: a window after one full-speed trade; the slow stage's 3 s kill is not in the median; the slow kill counts
GOOD = [r | {"streak": n} for r, n in zip((
    rep(1, 3.0, stage=0), rep(1, 1.0), rep(2, 2.0, lap=2), rep(1, 2.6, 3, 1, 1.6, True), rep(1, 1.2, 3, 2, 2.4),
    rep(1, 5.0, 3, 1, 1.8, traded=False)), (0, 1, 1, 1, 2, 0))]


class MasterTest(unittest.TestCase):
    def test_window_is_the_median_plus_the_slack(self) -> None:
        self.assertIsNone(M.window([1.0, 2.0]))
        self.assertAlmostEqual(M.window([1.0, 3.0, 2.0]) or 0, 2.6)
        self.assertAlmostEqual(M.window([1.0, 3.0, 2.0, 1.5]) or 0, 2.35)

    def test_the_plugin_has_the_same_numbers(self) -> None:
        model = (ROOT / "plugins/TradeDrill/Model.Master.cs").read_text()
        self.assertIn(f"MasterTrades = {M.MASTER_TRADES};", model)
        self.assertIn(f"MasterSlackS = {M.SLACK_S}f;", model)
        self.assertIn(f"TestMasterLap = {M.TEST_LAP}, TestMasterTrades = {M.TEST_TRADES};",
                      (ROOT / "plugins/TradeDrill/TradeDrill.Master.cs").read_text())

    def test_score_a_slow_kill_is_still_a_trade(self) -> None:
        self.assertEqual(M.score(GOOD), {"slow_kills": 1, "window_reps": 3})
        got = T.score([*GOOD, {"event": "timeup"}])
        self.assertEqual((got["slow_kills"], got["traded"], got["full_reps"], got["traded_pct"]), (1, 4, 5, 80.0))

    def test_checks(self) -> None:
        self.assertEqual(dict(M.checks(GOOD)), {M.WINDOW: True, M.AGAIN: True, M.COUNTS: True})
        self.assertEqual(dict(M.checks([])), {M.WINDOW: False, M.AGAIN: False, M.COUNTS: False})
        bad = [
            rep(1, 2.6, 3, 1, None),               # no window though he has a trade there
            rep(1, 2.6, 3, 1, 1.4, True),          # not the median + 0.6
            rep(1, 2.6, 3, 1, 1.6, False),         # past it, not slow
            rep(1, 1.2, 3, 1, 1.6, True),          # inside it, slow
            rep(1, 5.0, 3, 1, 1.6, True, traded=False),  # a miss is no slow kill
            rep(1, 1.2, 2, 1, 1.6),                # a window before lap 3
            rep(2, 1.2, 3, 1, None, True),         # slow with no window
            {k: v for k, v in rep(2, 1.2, 3).items() if k != "window_s"},  # not logged
        ]
        for r in bad:
            self.assertFalse(dict(M.checks([*GOOD[:2], r]))[M.WINDOW], r)

    def test_a_slow_kill_counts_for_the_run(self) -> None:
        reps = [rep(1, 1.0, 2), rep(1, 2.6, 2, 1, 1.6, True), rep(1, 5.0, 2, traded=False), rep(1, 1.0, 2, stage=0),
                rep(1, 1.0, 2), rep(1, 1.0, 3)]
        self.assertEqual(M.streaks(reps), [1, 2, 0, 0, 1, 1])
        for bad in ([r | {"streak": 0} if r["slow"] else r for r in GOOD],  # the slow kill not counted
                    [{k: v for k, v in r.items() if k != "streak"} for r in GOOD],  # not logged
                    [r | {"slow": False} for r in GOOD]):  # no slow kill seen
            self.assertFalse(dict(M.checks(bad))[M.COUNTS], bad)

    def test_a_slow_kill_owes_one_repeat_a_lap(self) -> None:
        spent: set = set()
        slow = rep(1, 2.6, 3, 1, 1.6, True) | {"streak": 1}
        self.assertFalse(M.owes(rep(1, 1.0, 3), spent))  # in time
        self.assertFalse(M.owes(slow | {"streak": 2}, spent))  # it cleared the spot
        self.assertTrue(M.owes(slow, spent))
        self.assertFalse(M.owes(slow, spent))  # once a lap
        self.assertTrue(M.owes(slow | {"spot": 2}, spent))
        self.assertTrue(M.owes(slow | {"lap": 4}, spent))

    def test_the_repeat_must_follow(self) -> None:
        for after in (rep(2, 1.0, 3), rep(1, 1.2, 3, 1, 2.2)):  # another spot; the same with its run at 1
            self.assertFalse(dict(M.checks([*GOOD[:4], after]))[M.AGAIN])


if __name__ == "__main__":
    unittest.main()
