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


class DroppedTest(unittest.TestCase):
    """Session 1798650052's row: Bombsite B vs Catwalk, 0 of 14 traces clear."""
    ROW = {"event": "spot_unseen", "map": "de_mirage", "spot": 12, "label": "Peeks: Bombsite B vs Catwalk", "dist": 780,
           "peek": "Bombsite B vs Catwalk", "me": [-1550.1, 162.2, -168.4], "killer": [-793.8, -29.8, -166.8]}

    def dropped(self, bot: tuple = (-791.1, -29.8, -167.2), start: tuple = (-1550.1, 162.2, -168.4), mp: str = "de_mirage",
                peek: str = "Bombsite B vs Catwalk", drill: str = "strafe", **row: object) -> bool:
        """The spot at `bot` and `start` now, against the row with `row` changed."""
        sp = {"map": mp, "peek": peek, "me": {"pos": list(start)}, "killer": {"pos": list(bot)}}
        return U.dropped(sp, [{"drill": "flow"}, {"drill": "strafe", "rows": None},
                              {"drill": drill, "rows": [{"result": "won"}, self.ROW | row]}])

    def test_the_real_sight_nearest_the_old_median_is_the_same_place(self) -> None:
        self.assertTrue(self.dropped())  # 2.7 u off
        self.assertGreater(U.SAME_U, 19.7)  # the most the median and that sight are apart on his spots

    def test_another_place_is_open_again(self) -> None:
        x, y, z = self.ROW["killer"]
        self.assertTrue(self.dropped((x, y + U.SAME_U - 0.1, z)))
        self.assertFalse(self.dropped((x, y + U.SAME_U + 0.1, z)))
        self.assertFalse(self.dropped(start=(-1500, 162.2, -168.4)))  # his start moved: another line to the bot

    def test_only_its_own_row_counts(self) -> None:
        for kw in ({"mp": "de_dust2"}, {"peek": "Apartments vs Apartments"}, {"drill": "peeks"}, {"event": None},
                   {"killer": None}, {"me": None}):  # an old row without the places says nothing of them
            self.assertFalse(self.dropped(**kw), kw)

    def test_the_plugin_logs_the_places(self) -> None:
        code = (PLUGIN / "StrafeDrill.Unseen.cs").read_text()
        for s in ('["peek"] = s.Peek', '["me"] = s.Me.Pos', '["killer"] = s.Killer.Pos'):
            self.assertIn(s, code)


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
        for s in ("bool Unseen = false, bool Blocked = false);", "Unseen(o.Unseen, o.Parked);", "List<int>? Unseen = null", "_unseen.ToList()"):
            self.assertIn(s, model)
        code = (PLUGIN / "StrafeDrill.Unseen.cs").read_text()
        for s in (f"public const int UnseenN = {U.UNSEEN_N};", '["event"] = "spot_unseen"', '["dist"] = s.Dist', "_d.Console(",
                  '["unseen_n"]', '["test_unseen"]', "_dropped.Add(Current);"):
            self.assertIn(s, code)


if __name__ == "__main__":
    unittest.main()
