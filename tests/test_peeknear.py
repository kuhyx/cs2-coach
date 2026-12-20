import re
import unittest
from pathlib import Path

from coach import peeknear

PLUGINS = Path(__file__).resolve().parent.parent / "plugins/PeekReplay"
CS = (PLUGINS / "NearMiss.cs").read_text()
NEAR_CS = (PLUGINS / "PeekReplay.Near.cs").read_text()


def rep(result="lost", ratio=0.71, ms=52, speed=58, **kw):
    return {"result": result, "weapon": "weapon_cz75a", "shots": 3, "speed": speed, "limit": 81.6,
            "release_speed_ratio": ratio, "letgo_ms": ms, "t": 5} | kw


class PeekNear(unittest.TestCase):
    def test_constants_match_the_plugin(self):
        self.assertEqual(float(re.search(r"ShowRatio = ([\d.]+)", CS).group(1)), peeknear.SHOW_RATIO)
        self.assertIn('"LOST: "', NEAR_CS)
        self.assertIn('"NO HIT: "', NEAR_CS)
        self.assertIn("ms after letting go: wait for the stop", CS)

    def test_told(self):
        self.assertEqual(peeknear.told(rep()), "LOST: 58 u/s, 52 ms after letting go: wait for the stop")
        self.assertEqual(peeknear.told(rep("spray_miss", speed=41, ms=102)), "NO HIT: 41 u/s, 102 ms after letting go: wait for the stop")

    def test_not_a_near_miss(self):
        for r in (rep(ratio=0.4), rep(ms=None), rep("won"), rep(weapon="weapon_ak47"), rep(ratio=None), rep(result="moved_burst")):
            self.assertIsNone(peeknear.told(r), r)
        self.assertTrue(peeknear.is_near(rep(ratio=0.5)))

    def test_score(self):
        rows = [rep(), rep(ratio=0.2, ms=300), rep("spray_miss"), rep("won"), rep(t=99), {"event": "timeup"}]
        self.assertEqual(peeknear.score(rows), {"near_stop_n": 3, "near_stop_pct": 75.0})
        self.assertEqual(peeknear.score(rows, [(0.0, 10.0)], 0.0)["near_stop_n"], 2)
        self.assertEqual(peeknear.score([rep("won")]), {"near_stop_n": 0, "near_stop_pct": None})

    def test_checks(self):
        ok = lambda reps: dict(peeknear.checks(reps))[peeknear.LOGGED]  # noqa: E731
        noshot = {"result": "timeout_unseen", "shots": 0, "release_speed_ratio": None, "letgo_ms": None}
        self.assertTrue(ok([rep(), rep(ms=None), noshot]))
        self.assertFalse(ok([]))
        self.assertFalse(ok([noshot]))  # nothing logged at all
        self.assertFalse(ok([rep(ratio=0.9)]))  # not speed / limit
        self.assertFalse(ok([rep(ms=-1)]))
        self.assertFalse(ok([rep(), noshot | {"letgo_ms": 4}]))
        self.assertFalse(ok([rep(), rep(limit=0)]))
        self.assertFalse(ok([rep(), rep(ratio=None)]))


if __name__ == "__main__":
    unittest.main()
