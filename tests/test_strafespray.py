"""coach.strafespray: a long-range held spray ends the strafe rep "sprayed" (review 1797862536)."""
from __future__ import annotations

import unittest

from coach import strafebig, strafeseed, strafespray as S
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def rep(result: str = "won", run: object = 2, rule: object = True, **kw: object) -> dict:
    return {"spot": 1, "result": result, "won": result == "won", "spray_run": run, "spray_rule": rule, "dist": 871,
            "weapon": "weapon_m4a1_silencer", **kw}


def sprayed(**kw: object) -> dict:
    return rep(S.SPRAYED, 5, True, hud_result="SPRAYED 5") | kw


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> tuple[bool, bool]:
        [(a, logged), (b, staged)] = S.checks(reps)
        self.assertEqual((a, b), (S.LOGGED, S.STAGED))
        return logged, staged

    def test_a_staged_spray(self) -> None:
        self.assertEqual(self.ok([rep(), sprayed(test_spray=True), rep("lost", 0, False, dist=300)]), (True, True))
        self.assertEqual(self.ok([rep(), sprayed(test_spray=True, spray_run=7), {"event": "complete"}]), (True, True))

    def test_what_fails(self) -> None:
        self.assertEqual(self.ok([]), (False, False))
        self.assertEqual(self.ok([{"result": "won"}]), (False, False))                  # an old row: nothing logged
        self.assertEqual(self.ok([rep(run=True)]), (False, False))
        self.assertEqual(self.ok([rep(run=-1)]), (False, False))
        self.assertEqual(self.ok([rep(rule=None)]), (False, False))
        self.assertEqual(self.ok([rep(), sprayed()]), (True, False))                    # nothing staged
        for bad in ({"spray_run": 4}, {"spray_rule": False}, {"won": True}, {"hud_result": "MOVING"}, {"dist": 849},
                    {"dist": None}, {"weapon": "weapon_awp"}, {"weapon": "weapon_ssg08"}):
            self.assertEqual(self.ok([sprayed(test_spray=True, **bad)]), (True, False), bad)
            self.assertEqual(self.ok([sprayed(test_spray=True), sprayed(**bad)]), (True, False), bad)

    def test_the_self_test_runs_them(self) -> None:
        names = [n for n, _ in strafeseed.test_checks([])]
        self.assertIn(S.LOGGED, names)
        self.assertIn(S.STAGED, names)

    def test_the_hud_sentence(self) -> None:
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "SPRAYED 5"}))


class ScoreTest(unittest.TestCase):
    def test_sprayed_reps_counted(self) -> None:
        self.assertEqual(S.score([]), {"sprayed": 0})
        rs = [rep(t=1), sprayed(t=2), sprayed(t=3), rep("lost", t=4)]
        self.assertEqual(S.score(rs), {"sprayed": 2})
        g = strafeseed.score(rs)
        self.assertEqual((g["sprayed"], g["reps"], g["won"]), (2, 4, 1))


class PluginTest(unittest.TestCase):
    def test_the_plugin_ends_a_held_spray(self) -> None:
        code = (PLUGIN / "StrafeDrill.Spray.cs").read_text()
        for s in (f"const int SprayShots = {S.SHOTS};", "SprayGapS = 0.25f", '"weapon_awp", "weapon_ssg08"', "s.Dist >= LongDist",
                  "_taps == _sprayTaps", 'EndRep("sprayed")', "{ Health: > 0 }", "Server.NextFrame(", '["spray_run"]',
                  '["spray_rule"]', '["test_spray"]', '"SPRAYED {SprayShots}"', "pawn.Health = TestSprayHp;",
                  "TestSprayGapS = 0.1f", "_sprayLast is not { } l || now - l < TestSprayGapS", "e.FireEvent(false);"):
            self.assertIn(s, code)
        self.assertIn(f"const float LongDist = {S.LONG_DIST}f;", (PLUGIN / "StrafeDrill.First.cs").read_text())
        main = (PLUGIN / "StrafeDrill.cs").read_text()
        self.assertLess(main.index("ResetFollow(s);"), main.index("ResetSpray(s);"))
        self.assertLess(main.index('EndRep("moving");'), main.index("SprayShot(s, Server.CurrentTime);"))
        judge = (PLUGIN / "StrafeDrill.Judge.cs").read_text()
        self.assertIn('or "sprayed" && !BlindPark', judge)
        self.assertIn(".Concat(SprayRow(s, result))", judge)
        self.assertIn("SprayHud(result) ?? ReleasedHud(moving) ?? Result(result, moving)", (PLUGIN / "StrafeDrill.Big.cs").read_text())
        self.assertIn("TestSprayArm(bot);", (PLUGIN / "StrafeDrill.First.cs").read_text())
        self.assertIn("TestLateFight(me, s, now); TestSprayFire(me, s, now); }", main)  # its run goes on in its name, Fight


if __name__ == "__main__":
    unittest.main()
