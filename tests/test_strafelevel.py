"""Strafe drill: a click level that steps down to 150 ms (coach.strafelevel, StrafeDrill.Level.cs)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path
from unittest import mock

from coach import strafebig, strafegoal, strafelate, strafelevel as L, strafeseed, strafestill

PLUGIN = Path(__file__).resolve().parent.parent / "plugins" / "StrafeDrill"


def rep(tap: float | None, stop: str = "late", moving: bool | None = False, up: float | None = None, **kw: object) -> dict:
    return {"result": "won", "stop": stop, "moving": moving, "tap_ms": tap, "up_ms": tap if up is None else up} | kw


def played(reps: list[dict]) -> list[dict]:
    """`reps` with the fields and the sentence the plugin gives them, from START."""
    steps, n, out = L.ladder(L.START, reps), 0, []
    for r, level, after in zip(reps, steps, steps[1:]):
        f = L.fast(r, level)
        n += f
        said = f"COUNTER {n}/99" if f and r["stop"] == "counter" else f"FAST {n}/99" if f else "RELEASED"
        out.append(r | {"click_level": level, "click_next": after, "fast": f, "fasts": n, "hud_result": said})
    return out


class StartTest(unittest.TestCase):
    def test_goes_on_where_the_last_session_left_it(self) -> None:
        self.assertEqual(L.start([]), 350)
        self.assertEqual(L.start([{"result": "won", "tap_ms": 200}, {"event": "timeup"}]), 350)  # rows from before the level
        rows = [{"click_next": 300}, {"click_next": 250}, {"result": "lost"}, {"event": "aborted"}]
        self.assertEqual(L.start(rows), 250)
        self.assertEqual(L.start([*rows, {"click_next": 350, "test": True}]), 250)  # a self-test's: no
        self.assertEqual(L.start([{"click_next": 50}]), 150)

    def test_reads_the_plugins_rows(self) -> None:
        with mock.patch.object(L.strafeflowrows, "past_rows", return_value=[{"click_next": 200}]) as p:
            self.assertEqual(L.start(), 200)
        p.assert_called_once_with("strafe")


class FastTest(unittest.TestCase):
    def test_a_real_tap_inside_the_level(self) -> None:
        self.assertTrue(L.fast(rep(350, up=380), 350))
        self.assertTrue(L.fast(rep(340, "still"), 350))
        self.assertFalse(L.fast(rep(351), 350))
        self.assertFalse(L.fast(rep(300, up=100), 350))  # the last tap was not his stop
        self.assertFalse(L.fast(rep(200, "moving", True), 350))
        self.assertFalse(L.fast(rep(None, "release"), 350))
        self.assertFalse(L.fast(rep(200, click_real=False), 350))  # the plugin's word wins
        self.assertTrue(L.fast(rep(200, up=20, click_real=True), 350))

    def test_a_counter_always_and_alone_at_150(self) -> None:
        self.assertTrue(L.fast(rep(100, "counter", up=300), 350))
        self.assertTrue(L.fast(rep(100, "counter"), 150))
        self.assertFalse(L.fast(rep(150, "late"), 150))
        self.assertFalse(L.fast(rep(100, "counter", True), 350))


class LadderTest(unittest.TestCase):
    def test_six_of_ten_step_it_down(self) -> None:
        self.assertEqual(L.ladder(350, [rep(200)] * 7), [350] * 6 + [300, 300])  # the window starts over
        self.assertEqual(L.ladder(350, [rep(None, "release", None)] * 3 + [rep(200)] * 6), [350] * 9 + [300])  # no shot: not in it
        self.assertEqual(set(L.ladder(350, ([rep(200)] * 5 + [rep(400)] * 5) * 4)), {350})  # 5 of 10: never
        self.assertEqual(L.ladder(350, [rep(340)] * 60)[-1], 300)  # too slow for the next one
        self.assertEqual(L.ladder(350, [rep(100, "counter")] * 60)[-1], 150)  # never under it


class RowsTest(unittest.TestCase):
    def test_score(self) -> None:
        self.assertEqual(L.score([rep(200)]), {"click_level_start": None, "click_level_end": None, "fasts": None})
        self.assertEqual(L.score([rep(400), *played([rep(200)] * 7)]), {"click_level_start": 350, "click_level_end": 300, "fasts": 7})
        self.assertEqual(strafeseed.score([])["fasts"], None)

    def test_checks(self) -> None:
        ok = lambda reps: L.checks(reps)[0][1]
        good = played([rep(200), rep(400), rep(120, "counter"), *[rep(200)] * 5, rep(320), rep(290, "still"), rep(None, "release", None)])
        self.assertEqual([r["click_next"] for r in good], [350] * 6 + [300] * 5)
        self.assertTrue(ok(good))
        self.assertTrue(ok(good[:1] + [good[1] | {"hud_result": "FINISH 40", "result": "unfinished"}] + good[2:]))
        self.assertFalse(ok([]))
        self.assertFalse(ok(played([rep(400)])))  # no FAST in the run
        self.assertFalse(ok([rep(200, hud_result="LATE 200 ms")]))  # a plugin without the level
        for bad in ({"hud_result": "LATE 200 ms"}, {"fasts": 2}, {"click_next": 300}, {"fast": False}):
            self.assertFalse(ok([good[0] | bad, *good[1:]]), bad)

    def test_the_other_checks_know_it(self) -> None:
        fast = {"hud_result": "FAST 3/10", "fast": True}
        late = rep(290, late_ms=290.0)
        self.assertTrue(strafelate.told(late | fast))
        self.assertFalse(strafelate.told(late | {"hud_result": "FAST 3/10"}))
        still = rep(290, "still")
        self.assertTrue(strafestill.checks([still | fast])[0][1])
        self.assertFalse(strafestill.checks([still | {"hud_result": "FAST 3/10"}])[0][1])
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "FAST 3/10"}))

    def test_the_finish_line_counts_them(self) -> None:
        row = {"result": "won", "counter_target": 10, "counters": 1}
        self.assertEqual(strafegoal.score([], [row | {"fasts": 10}]), {"counter_target": 10, "counters": 1, "goal_met": True})
        self.assertIs(strafegoal.score([], [row | {"fasts": 9}])["goal_met"], False)
        n = rep(100, "counter", counter_target=99, counters=1, fasts=4)
        self.assertTrue(strafegoal.checks([n | {"hud_result": "COUNTER 4/99"}])[0][1])
        self.assertFalse(strafegoal.checks([n | {"hud_result": "COUNTER 1/99"}])[0][1])


class PluginTest(unittest.TestCase):
    def test_the_same_numbers(self) -> None:
        cs = (PLUGIN / "StrafeDrill.Level.cs").read_text()
        self.assertIn(f"ClickFloor = {L.FLOOR}, ClickStep = {L.STEP}, ClickNeed = {L.NEED}, ClickWindow = {L.WINDOW};", cs)
        self.assertIn(f"PeekCounterS = {L.REAL_MS / 1000}f;", (PLUGIN / "StrafeDrill.Peek.cs").read_text())

    def test_counted_after_its_sentence_and_kept_over_a_reload(self) -> None:
        judge, model, goal = ((PLUGIN / f).read_text() for f in ("StrafeDrill.Judge.cs", "Model.cs", "StrafeDrill.Goal.cs"))
        self.assertLess(judge.index(".Concat(BigRow("), judge.index(".Concat(GoalRow("))  # LineNow(true) counts this rep itself
        self.assertLess(judge.index("FastHud() is"), judge.index("_stop switch"))
        self.assertRegex(model, r"new\(_shots, [^;]*\bClick, Fasts, _clickLast\.ToList\(\), ")
        self.assertIn("ClickLoad(k);", model)
        self.assertIn(".Concat(LevelRow())", goal)
        self.assertTrue(re.search(r"GoalMet => Goal > 0 && LineNow\(false\) >= Goal;", goal))


if __name__ == "__main__":
    unittest.main()
