"""coach.strafelate (idea 1797772856-1): a tap 150 to 500 ms before the shot is LATE, not RELEASED; the gate
still counts it a release; its late_pct in the score, the key log (coach.inputs) and the review's rep facts."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import review, serverdrills, strafebig, strafedrill, strafelate, strafepeek, strafeseed
from coach import inputs as IN
from tests.test_ctl_inputs import log

ROOT = Path(__file__).resolve().parent.parent


def row(stop: str, tap: float | None = None, moving: bool | None = False, **kw) -> dict:
    late = tap if stop == "late" else None
    word = {"late": f"LATE {tap:.0f} ms" if tap is not None else "LATE", "release": "RELEASED", "counter": "COUNTER"}
    return {"result": "won", "stop": stop, "moving": moving, "tap_ms": tap, "late_ms": late, "real_tap": tap is not None,
            "hud_result": word.get(stop, "STILL"), **kw}


class LateTest(unittest.TestCase):
    def test_the_window(self) -> None:
        self.assertEqual([strafelate.late(v) for v in (None, 150, 151, 300, 500, 501)],
                         [False, False, True, True, True, False])

    def test_released_counts_late_for_the_gate(self) -> None:
        self.assertTrue(strafelate.released(row("late", 190)))
        self.assertTrue(strafelate.released(row("release")))
        self.assertFalse(strafelate.released(row("late", 190, moving=True)))
        self.assertFalse(strafelate.released(row("counter", 90)))

    def test_score(self) -> None:
        rs = [row("late", 190), row("late", 300), row("release"), row("counter", 90), row("late", 210, moving=True),
              {"result": "timeout", "stop": None, "moving": None}]
        base = strafedrill.score(rs * 3)
        self.assertEqual((base["release"], base["counter"]), (9, 3))  # late stays a release, never a counter
        self.assertEqual(strafelate.score(rs * 3, base), {"late": 6, "late_pct": 40.0, "late_ms": 245.0,
                                                              "real_tap_pct": 75.0, "real_tap_ms": 190})
        self.assertEqual(strafelate.score(rs[:2], strafedrill.score(rs[:2]))["late_pct"], None)  # too few reps
        self.assertEqual(strafelate.score([row("late")], {"release_pct": 100.0})["late_ms"], None)
        s = strafeseed.score(rs * 3)
        self.assertEqual((s["late"], s["late_pct"], s["release_pct"]), (6, 40.0, 60.0))

    def test_self_test_check(self) -> None:
        ok = [row("late", 190), row("release", 600), row("release"), row("counter", 90), row("late", 210, moving=True)]
        self.assertEqual(strafelate.checks(ok)[0][1], True)
        self.assertFalse(strafelate.checks([row("release", 200)])[0][1])  # a late tap told RELEASED
        self.assertFalse(strafelate.checks([row("late", 100)])[0][1])  # a counter's tap told LATE
        self.assertFalse(strafelate.checks([row("late", 190) | {"hud_result": "RELEASED"}])[0][1])
        self.assertTrue(any(c[0] == strafelate.checks([])[0][0] for c in strafeseed.test_checks(ok)))

    def test_no_late_stop_played_fails(self) -> None:  # the staged late rep (StrafeDrill.LateTest.cs) must be there
        self.assertFalse(strafelate.checks([row("release", 600), row("counter", 90), row("still")])[0][1])
        self.assertFalse(strafelate.checks([])[0][1])
        self.assertFalse(strafelate.checks([row("late", 210, moving=True)])[0][1])  # it ended moving: not shown LATE
        unfinished = row("late", 230) | {"result": "unfinished", "hud_result": "FINISH 44"}
        self.assertFalse(strafelate.checks([unfinished])[0][1])  # FINISH is fine for it, but no LATE was shown
        self.assertTrue(strafelate.checks([unfinished, row("late", 190)])[0][1])
        self.assertTrue(strafelate.checks([row("late", 230) | {"result": "sprayed", "hud_result": "SPRAYED 5"}, row("late", 190)])[0][1])
        self.assertFalse(strafelate.checks([unfinished | {"late_ms": 100, "tap_ms": 100}, row("late", 190)])[0][1])

    def test_the_e2e_log_shows_the_staged_rep(self) -> None:
        self.assertTrue({"stop", "tap_ms", "late_ms", "test_late"} <= set(strafeseed.TEST_SHOW))
        self.assertIs(strafeseed.TEST_SHOW, serverdrills.DRILLS["strafe"].selftest.show)
        test = (ROOT / "plugins/StrafeDrill/StrafeDrill.LateTest.cs").read_text()
        self.assertIn('["test_late"]', test)
        self.assertLess(strafelate.COUNTER_MS / 1000, float(test.split("TestLateLeadS = ")[1].split("f")[0]))

    def test_the_staged_rep_shoots_late_when_its_ai_does_not(self) -> None:  # e2e first runs: no shot, or STILL 2-3 s on
        test = (ROOT / "plugins/StrafeDrill/StrafeDrill.LateTest.cs").read_text()
        fire = float(test.split("TestLateFireS = ")[1].split("f")[0])
        self.assertLess(float(test.split("TestLateLeadS = ")[1].split("f")[0]), fire)  # its own AI's shot first
        self.assertLess(fire, strafelate.LATE_MS / 1000)  # still late, not released
        self.assertIn("if (now - tap >= TestLateFireS) TestLateFire(me, s);", test)
        self.assertIn("if (_speed != null || _testFiredRep == _repStart) return;", test)

    def test_the_hud_word_is_one_sentence(self) -> None:
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "LATE 190 ms"}))

    def test_a_late_win_at_a_peeks_spot_fails(self) -> None:
        win = row("late", 190) | {"peek": "A", "counter_only": True, "won": True}
        self.assertFalse(strafepeek.checks([win])[0][1])

    def test_the_review_counts_it_apart(self) -> None:
        r = review.reps([row("late", 190), row("release"), row("counter", 90), row("still")])
        self.assertEqual((r["release_pct"], r["late_pct"], r["counter_pct"]), (50.0, 25.0, 25.0))

    def test_the_plugin_names_it(self) -> None:
        late = (ROOT / "plugins/StrafeDrill/StrafeDrill.Late.cs").read_text()
        judge = (ROOT / "plugins/StrafeDrill/StrafeDrill.Judge.cs").read_text()
        self.assertIn(f"LateS = {strafelate.LATE_MS / 1000}f", late)
        self.assertIn(f"CounterS = {strafelate.COUNTER_MS / 1000}f", judge)
        self.assertIn('"late" => $"LATE {_lateMs:0} ms"', judge)


class KeyLogTest(unittest.TestCase):
    LINES = ["1000,k+,a,,", "1300,k-,a,,", "1310,k+,d,,", "1360,k-,d,,", "1400,b+,1,,",  # counter, tap 90 ms before
             "3000,k+,a,,", "3300,k-,a,,", "3310,k+,d,,", "3360,k-,d,,", "3600,b+,1,,",  # counter, tap 290 ms: late
             "5000,k-,a,,", "5100,b+,1,,", "7000,b+,1,,"]  # release, still

    def test_late_taps_in_the_key_log(self) -> None:
        r = IN.analyze_log(log(self.LINES))
        self.assertEqual((r["counts"]["counter"], r["late"], r["late_pct"]), (2, 1, 25.0))  # the counts unchanged
        self.assertEqual(IN.analyze_log(log([]))["late_pct"], None)
        w = IN.analyze_log_window([log(self.LINES)], [(1000, 1010)])
        self.assertEqual((w["late_pct"], w["counter_pct"]), (25.0, 50.0))


if __name__ == "__main__":
    unittest.main()
