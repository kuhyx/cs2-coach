"""coach.strafeblocked: a rep the bot was never in his line of sight in is "blocked", no fail (review 1797861631)."""
from __future__ import annotations

import unittest

from coach import strafebig, strafeblocked as B, strafeseed, strafeunseen
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(result: str = "won", n: object = 1, clear: object = 0, **kw: object) -> dict:
    return {"spot": 1, "result": result, "won": result == "won", "sight_n": n, "sight_clear": clear, **kw}


def staged(**kw: object) -> dict:
    return rep(B.BLOCKED, 3, 0, test_unseen=True, hud_result="BLOCKED") | kw


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        [(name, good)] = B.checks(reps)
        self.assertEqual(name, B.STAGED)
        return good

    def test_staged_reps_blocked_and_a_clear_win(self) -> None:
        self.assertTrue(self.ok([staged(), staged(), rep("won", 4, 2)]))

    def test_a_hit_without_a_win_shows_the_trace_too(self) -> None:  # 2 of 15 runs on 2026-12-22 had no won rep
        self.assertTrue(self.ok([staged(), rep("moving", 4, 2, dmg_dealt=27)]))
        self.assertFalse(self.ok([staged(), rep("moving", 4, 0, dmg_dealt=27)]))   # hit, but no clear trace
        self.assertFalse(self.ok([staged(), rep("moving", 4, 2, dmg_dealt=0)]))    # clear, but never hit

    def test_what_fails(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.ok([rep("won", 4, 2)]))                              # nothing staged
        self.assertFalse(self.ok([staged(), rep("won", 4, 0)]))                    # no clear trace on a win
        self.assertFalse(self.ok([staged(), rep("lost", 4, 2)]))                   # only a lost rep was clear
        self.assertFalse(self.ok([staged(), rep("won", 4, True)]))
        self.assertFalse(self.ok([staged(result="timeout_unseen"), rep("won", 4, 2)]))
        self.assertFalse(self.ok([staged(hud_result="NO SHOT"), rep("won", 4, 2)]))
        self.assertFalse(self.ok([staged(sight_n=0), rep("won", 4, 2)]))           # never traced
        self.assertFalse(self.ok([staged(sight_n=True), rep("won", 4, 2)]))
        self.assertFalse(self.ok([staged(sight_clear=1), rep("won", 4, 2)]))

    def test_the_self_test_runs_it(self) -> None:
        self.assertIn(B.STAGED, [n for n, _ in strafeseed.test_checks([])])

    def test_hud_word_and_unseen_run(self) -> None:
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "BLOCKED"}))
        self.assertIn(B.BLOCKED, strafeunseen.UNSEENS)


class ScoreTest(unittest.TestCase):
    def test_blocked_reps_are_no_reps(self) -> None:
        rs = [rep("won", t=1), rep(B.BLOCKED, t=2), rep("lost", t=3), {"event": "complete", "t": 9}]
        g = strafeseed.score(rs)
        self.assertEqual((g["reps"], g["won"], g["won_pct"], g["blocked"]), (2, 1, 50.0, 1))
        self.assertEqual(B.score([]), {"blocked": 0})
        self.assertEqual(B.judged(rs), [rs[0], rs[2], rs[3]])


class PluginTest(unittest.TestCase):
    def test_the_plugin_traces_and_spares(self) -> None:
        code = (PLUGIN / "StrafeDrill.Blocked.cs").read_text()
        for s in (f'const string BlockedResult = "{B.BLOCKED}";', "Trace.TraceEndShape(", '["sight_n"]', '["sight_clear"]',
                  '_looks > 0 && _clearLooks == 0', 'result != "timeout_unseen"', 'result != "parked"'):
            self.assertIn(s, code)
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertLess(judge.index("result = PeekReleased(s, result);"), judge.index("result = Blocked(result);"))
        self.assertLess(judge.index("result = Blocked(result);"), judge.index("_d.Row("))
        self.assertIn('result == BlockedResult ? "BLOCKED" : "NO SHOT"', judge)
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("TestHide(bot);"), main.index("Look(me, bot, now);"))
        self.assertIn("ResetLook();", main)
        self.assertIn("if (!o.Blocked) _lapReps++;", (PLUGIN / "Model.cs").read_text())
        unseen = (PLUGIN / "StrafeDrill.Unseen.cs").read_text()
        for s in ("{Where(s)}", '["me"] = s.Me.Pos', ".Concat(SightRow())", "parked ? _unseen[Current] : 0"):
            self.assertIn(s, unseen)


if __name__ == "__main__":
    unittest.main()
