"""coach.strafeunseen: a timeout_unseen adds no weight, a spot unseen twice in a row is parked (review 1797772856)."""
from __future__ import annotations

import unittest

from coach import strafeseed, strafeunseen as U
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(spot: int, result: str = "won", n: object = 0, **kw: object) -> dict:
    return {"spot": spot, "result": result, "unseen_n": n, "weight": 1.0, **kw}


def staged(n: int, **kw: object) -> dict:
    return rep(2, U.UNSEEN, n, test_unseen=True) | kw


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, good)] = U.checks(reps)
        self.assertEqual(name, U.PARKED)
        return good

    def test_a_parked_spot_passes(self) -> None:
        good = [rep(1), staged(1), rep(3, U.UNSEEN, 1), staged(2), rep(1, "lost"), {"result": "won"}]
        self.assertTrue(self.ok(good))
        self.assertTrue(self.ok([staged(1, weight=3.0), staged(2, weight=2.5)]))  # an old bad rep left the window
        self.assertTrue(self.ok([staged(1, result="blocked"), staged(2, result="blocked"), rep(1, "blocked", 1)]))

    def test_what_fails(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.ok([staged(1)]))                                     # one staged rep only
        self.assertFalse(self.ok([staged(1), staged(2), staged(3)]))
        self.assertFalse(self.ok([staged(1), staged(2, spot=3)]))                  # two spots
        self.assertFalse(self.ok([staged(1), staged(2, result="lost")]))
        self.assertFalse(self.ok([staged(1), staged(1)]))                          # the run not counted
        self.assertFalse(self.ok([staged(1), staged(2, weight=3.0)]))              # +2 for the unseen rep
        self.assertFalse(self.ok([staged(1), staged(2), rep(2)]))                  # drawn again
        self.assertFalse(self.ok([staged(1), staged(2), rep(1, U.UNSEEN, 0)]))     # an unseen rep's run 0
        self.assertFalse(self.ok([staged(1), staged(2), rep(1, "won", 1)]))        # a seen rep's run not 0
        self.assertFalse(self.ok([staged(1), staged(2), rep(1, n=True)]))

    def test_the_self_test_runs_it(self) -> None:
        self.assertIn(U.PARKED, [n for n, _ in strafeseed.test_checks([])])


class ScoreTest(unittest.TestCase):
    def test_unseen_reps_and_parked_spots(self) -> None:
        park = {"event": "spot_unseen", "spot": 2, "label": "Long", "dist": 2383.0, "seed": None, "t": 6}
        rs = [rep(1, U.UNSEEN, 1, t=1), rep(2, U.UNSEEN, 2, t=5), park, {"event": "complete", "t": 9}]
        self.assertEqual(U.score(rs, rs[:2]), {"unseen": 2, "spots_unseen": [{"spot": 2, "label": "Long", "dist": 2383.0}]})
        g = strafeseed.score(rs)
        self.assertEqual((g["unseen"], g["spots_unseen"]), (2, [{"spot": 2, "label": "Long", "dist": 2383.0}]))
        self.assertEqual(U.score([], []), {"unseen": 0, "spots_unseen": []})


class PluginTest(unittest.TestCase):
    def test_the_plugin_parks_and_weighs(self) -> None:
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertIn('or "unfinished" or "timeout_alive" or "sprayed" && !BlindPark(result, s);', judge)
        self.assertNotIn('result.StartsWith("timeout");', judge)
        for s in (".Concat(UnseenRow(result))", 'result is "timeout_unseen" or BlockedResult, result == BlockedResult));', "SpotUnseen();", "TestUnseenGo();"):
            self.assertIn(s, judge)
        self.assertLess(judge.index("_tally.Record("), judge.index("SpotUnseen();"))
        self.assertLess(judge.index("TestLeave(s);"), judge.index("TestUnseenGo();"))
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("WalkIn(bot, s, now);"), main.index("TestHide(bot);"))
        model = (PLUGIN / "Model.cs").read_text()
        for s in ("bool Unseen = false, bool Blocked = false);", "Unseen(o.Unseen, o.Parked);", "List<int>? Unseen = null);", "_unseen.ToList()"):
            self.assertIn(s, model)
        code = (PLUGIN / "StrafeDrill.Unseen.cs").read_text()
        for s in (f"public const int UnseenN = {U.UNSEEN_N};", '["event"] = "spot_unseen"', '["dist"] = s.Dist', "_d.Console(",
                  '["unseen_n"]', '["test_unseen"]', "_dropped.Add(Current);"):
            self.assertIn(s, code)


if __name__ == "__main__":
    unittest.main()
