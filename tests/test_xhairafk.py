"""coach.xhairafk: the xhair drill's paused rep (no result), the same spot again with afk_s; the self-test's check."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import xhairafk as A
from coach import xhairchecks, xhairscore


def rep(spot: int = 2, **kw: object) -> dict:
    return {"t": 100.0, "result": "won", "won": True, "spot": spot, "label": f"Spot {spot}", "afk_s": None} | kw


def away(spot: int = 2, **kw: object) -> dict:
    return {"t": 99.0, "event": A.EVENT, "why": "idle", "spot": spot, "label": f"Spot {spot}", "idle_s": 0.05} | kw


class AfkOkTest(unittest.TestCase):
    def rows(self, *mid: dict) -> list[dict]:
        return [rep(1), {"event": "complete"}, *mid]

    def test_the_staged_pause_and_its_rep_again(self) -> None:
        ok = self.rows(away(), rep(afk_s=1.2))
        self.assertTrue(A.afk_ok(ok))
        self.assertEqual(A.checks(ok), [(A.CHECK, True)])
        self.assertEqual(A.paused(ok), 1)
        self.assertTrue(A.afk_ok(self.rows(away(), {"event": "other"}, rep(afk_s=1.2))))  # events between are skipped

    def test_a_wrong_pause(self) -> None:
        self.assertFalse(A.afk_ok(self.rows()))                                         # none
        self.assertFalse(A.afk_ok(self.rows(away())))                                   # nothing after it
        self.assertFalse(A.afk_ok(self.rows(away(), away(), rep(afk_s=1.2))))           # two
        self.assertFalse(A.afk_ok(self.rows(away(result="away"), rep(afk_s=1.2))))     # it has a result
        self.assertFalse(A.afk_ok(self.rows(away(why="scoreboard"), rep(afk_s=1.2))))   # not the idle one
        self.assertFalse(A.afk_ok(self.rows(away(idle_s=None), rep(afk_s=1.2))))
        self.assertFalse(A.afk_ok(self.rows(away(), rep(3, afk_s=1.2))))                # another spot
        self.assertFalse(A.afk_ok(self.rows(away(), rep(label="x", afk_s=1.2))))
        self.assertFalse(A.afk_ok(self.rows(away(), rep())))                            # no afk_s
        self.assertFalse(A.afk_ok(self.rows(away(), rep(afk_s=0.5))))                   # too short
        self.assertFalse(A.afk_ok(self.rows(away(), rep(afk_s=1.2), rep(afk_s=3.0))))   # afk_s elsewhere


class ScoreTest(unittest.TestCase):
    def test_an_away_row_counts_nowhere(self) -> None:
        reps = [rep(1)] * 3 + [rep(2)]
        self.assertEqual(xhairscore.score(reps + [away()])["reps"], 4)
        self.assertEqual(xhairscore.score(reps + [away()]), xhairscore.score(reps))

    def test_the_plugin_has_the_staged_time(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay" / "XhairReplay.Away.cs").read_text()
        self.assertIn(f"const float TestAwayS = {A.TEST_AWAY_S:g}f;", src)

    def test_the_staged_events_wait_for_the_hot_reload(self) -> None:
        # 2026-12-23: at 4 times the speed the e2e's reload cut the staged pause, so the new build staged it again
        d = Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay"
        # and a slow boot starts the map twice: the state kept from the first start is no hot reload, a running clock is
        core = (d.parent / "DrillCore" / "Drill.cs").read_text()
        self.assertEqual(core.count("TookOver = true;"), 1)
        self.assertLess(core.index('GetProperty("session").GetString() == s.Id'), core.index("TookOver = true;"))
        self.assertIn("        Started = null;\n        TookOver = false;", core)
        self.assertIn("_testAfk == 0 && _d.TookOver && _tally.Reps >= 1", (d / "XhairReplay.Away.cs").read_text())
        self.assertIn("_testVoided || _testAfk != 2 ||", (d / "XhairReplay.Void.cs").read_text())

    def test_the_drill_checks_have_it(self) -> None:
        self.assertIn((A.CHECK, False), xhairchecks.test_checks([rep()]))


if __name__ == "__main__":
    unittest.main()
