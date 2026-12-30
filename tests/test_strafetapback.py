"""Tap-and-click reps come back after an opening that ended at its cap (idea 1798650060-2, StrafeDrill.TapBack.cs)."""
from __future__ import annotations

import unittest

from coach import drillframes, strafeseed, strafetaps as T
from coach.paths import ROOT
from tests.test_strafetaps import ad, tap

PLUGIN = ROOT / "plugins" / "StrafeDrill"
OPENING = [tap("release"), tap("release"), tap("release"), tap("release", tap_end="cap"), tap(), tap(tap_end="clean")]


def back(block: int, stop: str = "counter", **kw: object) -> dict:
    return tap(stop, tap_back=block, **{"tap_back_end": None, **kw})


def played(*blocks: list[dict], mains: int = 4) -> list[dict]:
    """The self-test's session: the opening, then `mains` main reps before each block and after the last."""
    return OPENING + [r for b in blocks for r in [ad()] * mains + b] + [ad()] * mains


ONE = [back(1, "release")] * 3
TWO = [back(2), back(2, tap_back_end="clean")]


class ScoreTest(unittest.TestCase):
    def test_counted_apart_from_the_opening_and_out_of_the_gate(self) -> None:
        rs = [tap("release", tap_end="cap"), ad(), back(1), back(1, "release", early_ms=90), ad()]
        self.assertEqual(T.score(rs), {"tap_reps": 1, "tap_counter": 0, "tap_early_ms": None,
                                       "tap_back_reps": 2, "tap_back_counter": 1})
        self.assertEqual(T.out(rs), [rs[1], rs[4]])
        got, base = strafeseed.score(rs), strafeseed.score([rs[0], ad(), ad()])
        self.assertEqual((got.pop("tap_back_reps"), got.pop("tap_back_counter")), (2, 1))
        self.assertEqual((base.pop("tap_back_reps"), base.pop("tap_back_counter")), (0, 0))
        self.assertEqual(got, base)

    def test_the_review_line(self) -> None:
        rows = [tap("release", tap_end="cap"), ad(), back(1), back(1, "release"), ad(), back(2)]
        got = drillframes.brief({"drill": "strafe", "rows": rows})
        self.assertEqual(got["strafe_opening"], "tap-and-click opening: 1 reps, 0 counter-strafes, stopped at the 25-rep cap, never clean")
        self.assertEqual(got["strafe_tap_back"], "tap-and-click reps came back after it, 2 blocks: 3 reps, 2 counter-strafes, "
                                                 "not clean yet (8 of the last 10)")
        rows[-1]["tap_back_end"] = "clean"
        self.assertIn("2 counter-strafes, then clean (8", T.brief({"drill": "strafe", "rows": rows})["strafe_tap_back"])
        self.assertNotIn("strafe_tap_back", T.brief({"drill": "strafe", "rows": rows[:2]}))


class ChecksTest(unittest.TestCase):
    def ok(self, reps: list[dict]) -> bool:
        return dict(T.checks(reps))[T.BACK]

    def test_the_blocks(self) -> None:
        self.assertTrue(self.ok(played(ONE, TWO)))
        self.assertEqual([ok for _, ok in T.checks(played(ONE, TWO))][0], True)  # they don't break the opening's check
        self.assertIn((T.BACK, True), strafeseed.test_checks(played(ONE, TWO)))
        for name, reps in {
            "none came back": played(),
            "no opening": played(ONE, TWO)[len(OPENING):],
            "one block": played(ONE),
            "right after the opening": OPENING + ONE + [ad()] * 4 + TWO,
            "too soon": played(ONE, TWO, mains=3),
            "a wrong number": played(ONE, [back(3), back(3, tap_back_end="clean")]),
            "weight added": played(ONE[:2] + [back(1, "release", weight=3.0)], TWO),
            "another spot": played(ONE, [back(2, spot=4), back(2, tap_back_end="clean")]),
            "the bot shot": played(ONE, [back(2, dmg_taken=30), TWO[1]]),
            "the first one tapped": played([back(1)] + ONE[:2], TWO),
            "a short block": played(ONE[:2], [back(2), back(2, tap_back_end="clean")]),
            "clean, no end": played(ONE, [back(2), back(2)]),
            "more after the end": played(ONE, TWO, [back(3)]),
        }.items():
            with self.subTest(name):
                self.assertFalse(self.ok(reps))


class PluginTest(unittest.TestCase):
    def test_the_plugin_brings_them_back(self) -> None:
        code = (PLUGIN / "StrafeDrill.TapBack.cs").read_text()
        for s in (f"BackEvery = {T.BACK_EVERY}, BackReps = {T.BACK_REPS};",
                  f"TestBackEvery = {T.TEST_BACK_EVERY}, TestBackReps = {T.TEST_BACK_REPS};",
                  '["tap_back"] = _tally.TapBack!.Block, ["tap_back_end"] = clean ? "clean" : null',
                  'end != "cap" && !_d.Test || t.TapClean(window, need) || _d.Gone.Contains(spot)',  # clean, or he skipped the spot
                  "t.TapBackNow(every, reps, !_wBlock && !WDue(se))",  # never in the W part
                  "may && !_again &&", "Hidden = null;"):
            self.assertIn(s, code)

    def test_the_other_files_know_them(self) -> None:
        taps = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in ("return TapBackStart(se, i) || _tally.TapEnd == null ? i : null;", "if (_backRep) return new(TapBackRow(counter).Concat(TapStood()));",
                  "if (_backRep) TapBackRecord();", "(k.TapReps, k.TapRetried, k.TapBack);", "|| TestBackNoTap);"):
            self.assertIn(s, taps)
        model = (PLUGIN / "Model.cs").read_text()
        self.assertIn("TapBlocks? TapBack = null", model)  # kept over a hot reload
        self.assertIn("TapRetried, TapBack", model)
        self.assertIn("if (_wBlock || _tapRep ||", (PLUGIN / "StrafeDrill.Forward.cs").read_text())  # a block ends before PART 3
        self.assertIn("&& !_tapRep", (PLUGIN / "StrafeDrill.LateTest.cs").read_text())


if __name__ == "__main__":
    unittest.main()
