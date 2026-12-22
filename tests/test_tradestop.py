"""The trade drill's stop on every first shot (review 1797606066): coach.tradestop, its rule as TradeDrill.Stop.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradestop as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(result: str, stop: str | None = "still", speed: float | None = 3.0, stop_ms: int | None = None) -> dict:
    return {"result": result, "traded": result == "traded", "stop": stop, "speed": speed, "limit": 73.1,
            "moving": None if speed is None else speed > 73.1, "stop_ms": stop_ms,
            "first_shot_s": None if stop is None else 0.5, "stop_rule_ok": stop is not None}


class ScoreTest(unittest.TestCase):
    def test_counter_and_moving_pct_of_the_reps_with_a_first_shot(self) -> None:
        g = T.score([rep("traded", "counter", 10.0, 120), rep(S.TRADED_MOVING, "moving", 150.0), rep("lost", "release", 20.0, 40),
                     rep("lost", "moving", 140.0), rep("missed_unseen", None, None)])
        self.assertEqual((g["shots"], g["counter_pct"], g["moving_pct"], g["traded_moving"], g["traded"]), (4, 25.0, 50.0, 1, 1))
        self.assertEqual(g["stops"], {"counter": 1, "release": 1, "still": 0, "moving": 2})
        none = T.score([rep("missed_unseen", None, None), {"result": "lost"}])
        self.assertEqual((none["shots"], none["counter_pct"], none["moving_pct"]), (0, None, None))

    def test_on_the_move(self) -> None:
        self.assertTrue(S.on_the_move(rep("traded", "moving", 150.0)))
        self.assertTrue(S.on_the_move(rep("traded", "release", 20.0, 79)))
        self.assertFalse(S.on_the_move(rep("traded", "release", 20.0, 80)))
        self.assertFalse(S.on_the_move(rep("traded", "counter", 20.0, 30)))
        self.assertFalse(S.on_the_move(rep("traded")))


class ChecksTest(unittest.TestCase):
    def test_the_self_tests_checks(self) -> None:
        good = [rep("traded"), rep(S.TRADED_MOVING, "moving", 250.0), rep("lost", "release", 20.0, 30),
                rep("missed_unseen", None, None), rep("traded", "release", 20.0, 100)]
        self.assertTrue(all(dict(S.checks(good)).values()))
        self.assertFalse(any(dict(S.checks([])).values()))
        bad = dict(S.checks([rep("traded", "moving", 250.0), rep("lost", "moving", 10.0)]))
        self.assertFalse(bad[S.LOGGED])   # moving under the limit
        self.assertFalse(bad[S.MOVED])    # no traded_moving
        self.assertFalse(bad[S.EXACT])    # a moving trade counted
        self.assertFalse(dict(S.checks([rep("lost") | {"first_shot_s": None}]))[S.LOGGED])  # a stop with no shot
        self.assertFalse(dict(S.checks([rep("traded"), rep("lost", None, None) | {"first_shot_s": 0.4}]))[S.LOGGED])  # a shot, no stop
        self.assertFalse(dict(S.checks([rep("traded", "release", 20.0, 30)]))[S.EXACT])  # a quick release counted
        self.assertFalse(dict(S.checks([rep(S.TRADED_MOVING) | {"traded": True}]))[S.MOVED])
        self.assertTrue({S.LOGGED, S.MOVED, S.EXACT} <= set(dict(T.test_checks([]))))


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (PLUGIN / "TradeDrill.Stop.cs").read_text()
        self.assertIn(f'TradedMoving = "{S.TRADED_MOVING}";', cs)
        self.assertIn(f"TestPushV = {S.TEST_PUSH_V:g}f;", cs)
        self.assertIn("if (result != \"traded\" || !_first.Moving) return result;", cs)
        self.assertIn('Include="../PeekReplay/FirstStop.cs"', (PLUGIN / "TradeDrill.csproj").read_text())
        first = (ROOT / "plugins" / "PeekReplay" / "FirstStop.cs").read_text()
        self.assertIn(f"ReleaseMinS = {S.RELEASE_MIN_MS / 1000:g}f;", first)
        main = (PLUGIN / "TradeDrill.cs").read_text()
        self.assertIn("Moved(result)", main)
        self.assertIn(".Concat(StopRow(s))", main)
        self.assertIn('[JsonPropertyName("limit")] public float Limit', (PLUGIN / "Model.cs").read_text())
        self.assertIn("FirstShot(e.Userid, Current);", (PLUGIN / "TradeDrill.Late.cs").read_text())


if __name__ == "__main__":
    unittest.main()
