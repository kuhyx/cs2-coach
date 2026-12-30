"""coach.strafefollow: the strafe drill scores the follow-up after a first hit that leaves the bot alive (review 1797772856)."""
from __future__ import annotations

import unittest

from coach import review, strafebig, strafefollow as F, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"
NONE = {"follow_need": False, "first_hit_hp": None, "follow_ms": None, "follow_hit": None, "follow_speed": None,
        "finish_ms": None, "finish_hp": None}


def rep(result: str = "won", **kw: object) -> dict:
    return {"result": result, "won": result == "won", "clean": False, **NONE, **kw}


def follow(result: str = "won", ms: float | None = 230.0, hit: bool | None = True, **kw: object) -> dict:
    return rep(result, **({"follow_need": True, "first_hit_hp": 44, "follow_ms": ms, "follow_hit": hit,
                           "follow_speed": None if ms is None else 12.5} | kw))


def unfinished(**kw: object) -> dict:
    return follow("unfinished", hit=False, **({"finish_hp": 44, "hud_result": "FINISH 44"} | kw))


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> list[bool]:
        return [good for _, good in F.checks(reps)]

    def test_a_self_test_with_an_unfinished_rep_passes(self) -> None:
        reps = [rep(clean=True), follow(finish_ms=300.0, clean=True), unfinished(test_follow=True)]
        self.assertEqual(self.ok(reps), [True, True])
        self.assertEqual(self.ok(reps[:2]), [True, False])           # no unfinished rep in the self-test
        self.assertEqual(self.ok(reps[:2] + [unfinished()]), [True, False])  # not the self-test's own
        self.assertEqual(self.ok([rep(), unfinished(test_follow=True)]), [True, True])
        self.assertEqual(self.ok([]), [False, False])
        self.assertEqual(self.ok([{"result": "won"}]), [False, False])  # rows from before

    def test_the_fields_agree(self) -> None:
        for bad in (rep(follow_ms=200.0), rep(follow_need=None), follow(hit=None), follow(first_hit_hp=0),
                    follow(clean=True, finish_ms=520.0)):
            self.assertFalse(self.ok([bad, unfinished(test_follow=True)])[0], bad)
        self.assertTrue(self.ok([follow(ms=None, hit=None), follow(clean=False, finish_ms=520.0), unfinished(test_follow=True)])[0])
        self.assertFalse(self.ok([follow(ms=None, hit=None)])[0])    # no follow-up shot logged anywhere

    def test_an_unfinished_rep_shows_finish_and_the_hp_left(self) -> None:
        for bad in ({"hud_result": "FINISH 8"}, {"finish_hp": 0, "hud_result": "FINISH 0"}, {"finish_hp": None},
                    {"won": True}, {"hud_result": "STILL"}):
            self.assertEqual(self.ok([unfinished(test_follow=True, **bad)])[1], False, bad)
        self.assertFalse(self.ok([unfinished(test_follow=True, follow_ms=None, follow_hit=None, follow_speed=None)])[1])
        self.assertFalse(self.ok([unfinished(test_follow=True), unfinished(hud_result="FINISH")])[1])
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "FINISH 44"}))
        self.assertFalse(strafebig.one_sentence({"hud_lines": 1, "hud_result": "FINISH 44 hp"}))

    def test_the_self_test_runs_them(self) -> None:
        names = [n for n, _ in strafeseed.test_checks([])]
        self.assertIn(F.LOGGED, names)
        self.assertIn(F.UNFINISHED, names)

    def test_unfinished_is_a_fail_in_the_review(self) -> None:
        self.assertIn("unfinished", review.FAIL)


class ScoreTest(unittest.TestCase):
    def test_how_he_finished(self) -> None:
        reps = [rep(), follow(ms=200.0), follow(ms=300.0, hit=False), follow(ms=None, hit=None), unfinished(follow_ms=400.0)]
        self.assertEqual(F.score(reps), {"unfinished": 1, "follow_need": 4, "follow_ms": 300.0, "follow_hit_pct": 33.3})
        self.assertEqual(F.score([rep()]), {"unfinished": 0, "follow_need": 0, "follow_ms": None, "follow_hit_pct": None})
        g = strafeseed.score([rep(), unfinished(t=5), {"event": "complete", "t": 9}])
        self.assertEqual((g["unfinished"], g["follow_need"], g["follow_hit_pct"]), (1, 1, 0.0))


class PluginTest(unittest.TestCase):
    def test_the_plugin_logs_and_scores_the_finish(self) -> None:
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        for s in ("ResetFollow(s);", "FollowShot(me, speed);", "FollowHurt(e.Health, _firstHitAt == null);"):
            self.assertIn(s, main)
        self.assertLess(main.index("ResetBurst(s);"), main.index("ResetFollow(s);"))  # it reads _testBurst
        self.assertLess(main.index("FollowHurt("), main.index("_firstHitAt ??= Server.CurrentTime;"))
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        for s in ("result = Unfinished(result);", "!stood && FinishedFast;", ".Concat(FollowRow(result))", 'or "unfinished" or'):
            self.assertIn(s, judge)
        self.assertLess(judge.index("result = Unfinished(result);"), judge.index("result = PeekReleased(s, result);"))
        code = (PLUGIN / "StrafeDrill.Follow.cs").read_text()
        for s in (f"const double FinishMs = {F.FINISH_MS};", '$"FINISH {_botHp}"', 'result is "won" or "prefire" or "trade"',
                  '(result == "lost" || result.StartsWith("timeout")) ? "unfinished"', 'row["test_follow"] = _testFollow;',
                  'EndRep("lost");  // no suicide'):
            self.assertIn(s, code)
        for k in ("follow_need", "first_hit_hp", "finish_hp", "follow_ms", "follow_hit", "follow_speed", "finish_ms"):
            self.assertIn(f'["{k}"]', code)
        big = (PLUGIN / "StrafeDrill.Big.cs").read_text()
        self.assertIn("FinishHud(result) ?? SprayHud(result) ?? ReleasedHud(moving) ?? Result(result, moving)", big)
        self.assertIn("+ FollowText()", big)

    def test_the_self_test_staging_cannot_miss(self) -> None:  # e2e 1797947111, 1797947353: spot 3 only, too few reps
        code = (PLUGIN / "StrafeDrill.Follow.cs").read_text()
        self.assertIn("_testFollow = false;", code)
        self.assertIn("if (!(_testFollow = TestFollowHere())) return;", code)  # at the follow-up shot, so it had one
        self.assertIn('if (_testFollow && result == "unfinished") _testFollowed = true;', code)  # else the next rep
        test = (PLUGIN / "StrafeDrill.FollowTest.cs").read_text()
        here = test[test.index("bool TestFollowHere()"):].split(";")[0]
        for s in ("!_testFollowed", "ClosePistol: false", "!_testBurst", "_testLate != true", "!TestUnseen"):
            self.assertIn(s, here)
        for s in ("Seed", "CounterOnly", "_fwd"):  # any spot, a W rep too: the unseen staging may park the plain one
            self.assertNotIn(s, here)

    def test_the_bot_lets_go_at_the_fight_for_the_judge(self) -> None:  # up_ms was null at a release (e2e 1797947353)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        engage = main[main.index("void Engage("):main.index("HookResult OnFire(")]
        self.assertIn("TestLetGo();", engage)
        self.assertNotIn("_testKeys = 0;", engage)
        test = (PLUGIN / "StrafeDrill.FollowTest.cs").read_text()
        let = test[test.index("void TestLetGo()"):]
        for s in ("_testKeys = 0;", "if (!_d.Test) return;", "KeyUp(0, Server.CurrentTime);", "_keys = 0;"):
            self.assertIn(s, let)
        self.assertLess(let.index("KeyUp(0"), let.index("_keys = 0;"))  # KeyUp reads the keys held before


if __name__ == "__main__":
    unittest.main()
