"""The trade drill's ladder (review 1797606066): coach.tradestage, its rule as Model.cs Progress.Record."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradestage as S
from coach.paths import ROOT


def rep(spot: int, result: str, stage: int | None = None) -> dict:
    r = {"t": 1.0, "spot": spot, "result": result, "traded": result == "traded", "secs": 1.0}
    return r if stage is None else r | {"stage": stage}


class RuleTest(unittest.TestCase):
    def test_a_trade_goes_up_three_misses_in_a_row_go_down(self) -> None:
        reps = [rep(1, "lost"), rep(1, "traded"), rep(2, "missed_unseen"), rep(1, "traded"), rep(1, "lost"),
                rep(1, "missed_late"), rep(1, "lost"), rep(1, "lost"), rep(1, "traded"), rep(2, "traded")]
        self.assertEqual(S.stages(reps), [0, 0, 0, 1, 1, 1, 1, 0, 0, 0])

    def test_misses_at_stage_0_stay_there_and_a_trade_ends_the_row(self) -> None:
        reps = [rep(1, "lost")] * 4 + [rep(1, "traded"), rep(1, "lost"), rep(1, "lost"), rep(1, "traded"),
                                       rep(1, "lost"), rep(1, "lost")]
        self.assertEqual(S.stages(reps), [0, 0, 0, 0, 0, 1, 1, 1, 1, 1])

    def test_ladder_ok(self) -> None:
        good = [rep(1, "traded", 0), rep(2, "lost", 0), rep(2, "traded", 0), rep(1, "traded", 1), rep(2, "traded", 1)]
        self.assertTrue(S.ladder_ok(good))
        self.assertFalse(S.ladder_ok(good[:3]))  # no spot traded at full speed
        self.assertFalse(S.ladder_ok([rep(1, "traded", 1)]))  # started at full speed
        self.assertFalse(S.ladder_ok([rep(1, "traded"), rep(1, "traded")]))  # an old plugin: no stage logged
        self.assertFalse(S.ladder_ok([]))
        self.assertIn(S.CHECK, dict(T.test_checks([])))
        self.assertIn("stage", T.TEST_FIELDS)


class ScoreTest(unittest.TestCase):
    def test_only_full_speed_reps_count(self) -> None:
        rs = [rep(1, "traded", 0), rep(1, "traded", 1) | {"secs": 2.0}, rep(1, "lost", 1), rep(2, "lost", 0),
              {"t": 2.0, "event": "complete", "cleared": 1, "spots": 2}]
        g = T.score(rs)
        self.assertEqual((g["reps"], g["full_reps"], g["traded"], g["traded_pct"], g["secs"]), (4, 2, 1, 50.0, 2.0))
        self.assertEqual((g["slow_reps"], g["slow_traded"]), (2, 1))
        self.assertIsNone(T.score(rs[:1] + rs[3:])["traded_pct"])  # ended, no full-speed rep
        self.assertIsNone(T.score([rep(1, "traded", 0)] * 12)["traded_pct"])  # slow reps never make MIN_REPS


class PluginTest(unittest.TestCase):
    def test_the_constants_are_the_plugins(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "Model.cs").read_text()
        self.assertIn(f"Top = {S.TOP}, Down = {S.DOWN};", cs)
        self.assertIn(f"SlowReactS = {S.SLOW_REACT_S:g}f;", cs)
        self.assertIn("if (won && Stage[i] == Top) Wins[i]++;", cs)
        self.assertIn('["stage"] = stage', (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text())


if __name__ == "__main__":
    unittest.main()
