"""Strafe drill: a finish line in COUNTERs (coach.strafegoal, StrafeDrill.Goal.cs)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path
from unittest import mock

from coach import strafebig, strafegoal as G, strafeseed

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "StrafeDrill"


def end(t: int, met: bool, **kw: object) -> dict:
    return {"event": "complete" if met else "timeup", "counter_target": t, "counters": t if met else 3, "goal_met": met} | kw


def rep(stop: str, moving: bool = False, n: int = 0, said: str = "RELEASED", **kw: object) -> dict:
    return {"result": "won", "stop": stop, "moving": moving, "counter_target": G.TEST_TARGET, "counters": n, "hud_result": said} | kw


class TargetTest(unittest.TestCase):
    def test_starts_at_10_and_rises_by_5_once_reached(self) -> None:
        self.assertEqual(G.target([]), 10)
        self.assertEqual(G.target([{"event": "timeup", "reps": 30}]), 10)  # an end row from before the target
        self.assertEqual(G.target([end(10, True)]), 15)
        self.assertEqual(G.target([end(10, True), end(15, False)]), 15)  # not reached: the same again
        self.assertEqual(G.target([end(15, True), end(99, True, test=True), {"result": "won"}]), 20)  # a test's: no

    def test_reads_the_plugins_rows(self) -> None:
        with mock.patch.object(G.strafeflowrows, "past_rows", return_value=[end(20, True)]) as p:
            self.assertEqual(G.target(), 25)
        p.assert_called_once_with("strafe")

    def test_past_rows_of_the_strafe_folder(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "results.jsonl").write_text('{"event": "timeup"}\nnot json\n[1]\n')
            with mock.patch("coach.serverdrills.folder", return_value=Path(d)) as f:
                self.assertEqual(G.strafeflowrows.past_rows("strafe"), [{"event": "timeup"}])
            f.assert_called_once_with("strafe")


class ScoreTest(unittest.TestCase):
    def test_from_the_end_row_else_the_last_rep(self) -> None:
        self.assertEqual(G.score([end(10, True)], []), {"counter_target": 10, "counters": 10, "goal_met": True})
        reps = [rep("counter", n=1), {"result": "won"}]
        self.assertEqual(G.score(reps, reps), {"counter_target": 99, "counters": 1, "goal_met": False})
        self.assertEqual(G.score([], []), {"counter_target": None, "counters": None, "goal_met": None})
        self.assertIn("goal_met", strafeseed.score([end(10, False)]))


class ChecksTest(unittest.TestCase):
    def test_each_counter_counted_and_said(self) -> None:
        ok = lambda reps: G.checks(reps)[0][1]
        self.assertFalse(ok([]))
        good = [rep("release"), rep("counter", n=1, said="COUNTER 1/99"), rep("counter", True, n=1, said="MOVING"),
                rep("counter", n=2, said="FINISH 40", result="unfinished"), rep("still", n=2, said="STILL"),
                rep("counter", n=3, said="SPRAYED 5", result="sprayed")]  # SPRAYED outranks it too
        self.assertTrue(ok(good))
        self.assertTrue(ok([rep("release")]))  # no COUNTER in the run: still fine
        self.assertFalse(ok([rep("counter", n=1, said="COUNTER 120 ms")]))  # the ms, not the count
        self.assertFalse(ok([rep("counter", n=0, said="COUNTER 0/99")]))  # not counted
        self.assertFalse(ok([rep("release") | {"counter_target": 10}]))
        for s in ("COUNTER 3/10", "COUNTER 120 ms"):
            self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": s}))


class PluginTest(unittest.TestCase):
    def test_the_plugin_counts_and_ends_on_it(self) -> None:
        goal = (PLUGIN / "StrafeDrill.Goal.cs").read_text()
        for s in ('[JsonPropertyName("counter_target")]', 'public int Counters => _counter;',
                  '$"COUNTER {CountersNow(true)}/{Goal}"', '$"COUNTER {t:0} ms"', '["counter_target"] = Goal, ["counters"] = CountersNow(counted)',
                  '(row["counter_target"], row["counters"], row["goal_met"]) = (Goal, CountersNow(false), GoalMet)'):
            self.assertIn(s, goal)
        self.assertIn("GoalEnds => GoalMet && _d.SecondsLeft() >= LastS;", goal)  # the last minutes are played here
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        for s in ('"counter" => CounterHud(),', '.Concat(GoalRow(_stop == "counter" && moving == false && !_tapRep))',
                  '|| GoalEnds)', 'Finish(_d.TimeUp() && !GoalMet ? "timeup" : "complete");',
                  '_tally.Record(new Outcome(moving, _stop == "counter" && moving == false,'):
            self.assertIn(s, judge)
        self.assertLess(judge.index(".Concat(GoalRow("), judge.index("_tally.Record("))  # the row's count: this rep's too
        self.assertIn("_d.Row(GoalEnd(new Dictionary", (PLUGIN / "StrafeDrill.cs").read_text())
        self.assertIn("public sealed partial class Session", (PLUGIN / "Model.cs").read_text())
        self.assertTrue(re.search(r"GoalDone\(\) \?\? \(", (PLUGIN / "StrafeDrill.Big.cs").read_text()))


if __name__ == "__main__":
    unittest.main()
