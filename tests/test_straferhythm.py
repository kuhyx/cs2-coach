"""coach.straferhythm (idea 1798650748-2): two clicks in the pause before a tap-and-click rep, the click level less 50 ms
apart, until 8 of the last 10 were inside the level; the row's rhythm_ms and the self-test check."""
from __future__ import annotations

import unittest

from coach import strafelevel, straferhythm as R, strafeseed
from coach.paths import ROOT
from tests.test_strafetapback import ONE, OPENING, TWO, played
from tests.test_strafetaps import ad, tap

PLUGIN = ROOT / "plugins" / "StrafeDrill"
IN, OUT = tap(tap_ms=90), tap("release", tap_ms=None)  # a tap rep inside the level, one without a tap


def on(rows: list[dict], **kw: int) -> list[int | None]:
    return [gap for _, gap in R.gaps(rows, **kw)]


def selftest() -> list[dict]:
    """The self-test's session (the opening twice, two blocks), each tap rep with the clicks it should have had."""
    rows = [{**r, "tap_ms": 90 if r["stop"] == "counter" else None} for r in played(ONE, TWO)]
    for r, gap in R.gaps(rows, window=R.TEST_WINDOW, need=R.TEST_NEED):
        r["rhythm_ms"] = gap
    rows[0]["rhythm_ms"] = None
    return rows


class TapTest(unittest.TestCase):
    def test_a_real_tap_and_a_shot_that_stood(self) -> None:
        self.assertEqual(R.tap_ms(IN), 90)
        self.assertEqual(R.tap_ms(tap("still", tap_ms=250, real_tap=True)), 250)
        self.assertEqual(R.tap_ms(tap("release", tap_ms=250, up_ms=240)), 250)  # a row from before real_tap
        self.assertIsNone(R.tap_ms(tap("release", tap_ms=250, real_tap=False)))
        self.assertIsNone(R.tap_ms(tap("moving", moving=True, tap_ms=40, real_tap=True)))
        self.assertIsNone(R.tap_ms(tap(moving=None, tap_ms=None)))  # no shot
        self.assertIsNone(R.tap_ms(tap()))  # a row without the field


class GapsTest(unittest.TestCase):
    def test_on_until_eight_of_the_last_ten_were_inside(self) -> None:
        self.assertEqual(on([OUT] * 2 + [IN] * 10), [300] * 9 + [None] * 2)  # the session's first rep has no pause before it
        late = [OUT] * 2 + [IN] * 8 + [OUT] * 3
        self.assertEqual(on(late)[-3:], [None] * 3)
        self.assertEqual(on([*late, OUT])[-1], 300)  # 7 of the last 10: back on

    def test_the_level_moves_the_gap_and_what_is_inside(self) -> None:
        slow = tap("still", tap_ms=320, real_tap=True)
        rows = [slow] * 9 + [ad(click_next=300), slow, ad(click_next=150), slow]
        self.assertEqual(on(rows), [300] * 7 + [None, 250, 100])  # 320 is inside 350, not inside 300
        self.assertEqual(on([slow, slow], level=strafelevel.FLOOR), [100])  # it ends at 100 ms

    def test_a_block_after_main_reps(self) -> None:
        rows = [ad(), tap(), ad(), ad(), tap(), tap()]
        self.assertEqual([r for r, _ in R.gaps(rows)], [rows[1], rows[4], rows[5]])
        self.assertEqual(R.gaps([ad(), ad()]), [])

    def test_played_to_a_server_tick(self) -> None:
        self.assertTrue(R.played({"rhythm_ms": 297}, 300))
        self.assertTrue(R.played({"rhythm_ms": 313}, 300))
        self.assertFalse(R.played({"rhythm_ms": 330}, 300))
        self.assertFalse(R.played({"rhythm_ms": None}, 300))
        self.assertTrue(R.played({"rhythm_ms": None}, None))
        self.assertFalse(R.played({"rhythm_ms": 300}, None))
        self.assertTrue(R.played({}, None))  # an older row


class ChecksTest(unittest.TestCase):
    def ok(self, rows: list[dict]) -> bool:
        (name, ok), = R.checks(rows)
        self.assertEqual(name, R.CHECK)
        return ok

    def broken(self, i: int, **kw: object) -> bool:
        rows = selftest()
        rows[i] = {**rows[i], **kw}
        return self.ok(rows)

    def test_a_good_run(self) -> None:
        rows = selftest()
        self.assertEqual([r.get("rhythm_ms", "main") for r in rows],
                         [None, 300, 300, 300, 300, None, *["main"] * 4, None, None, None, *["main"] * 4, 300, None, *["main"] * 4])
        self.assertTrue(self.ok([*rows, {"event": "complete"}]))
        self.assertTrue(dict(strafeseed.test_checks(rows))[R.CHECK])

    def test_the_hot_reload_may_cut_the_second_reps_pause(self) -> None:
        self.assertTrue(self.broken(1, rhythm_ms=None))
        self.assertFalse(self.broken(1, rhythm_ms=200))
        self.assertFalse(self.broken(2, rhythm_ms=None))  # no other pause

    def test_each_way_to_fail(self) -> None:
        self.assertFalse(self.ok([]))
        self.assertFalse(self.broken(3, rhythm_ms=250))  # the wrong gap
        self.assertFalse(self.broken(5, rhythm_ms=300))  # on though he was inside
        rows = selftest()
        del rows[2]["rhythm_ms"]
        self.assertFalse(self.ok(rows))  # a tap row without the field
        self.assertFalse(self.ok(selftest()[:17]))  # no block's first rep with the clicks
        self.assertFalse(self.ok(selftest()[:4]))  # never off

    def test_rows_from_before_it(self) -> None:
        self.assertFalse(self.ok(OPENING))
        self.assertFalse(self.ok([{"result": "won"}, {"kind": "tap", "result": "timeout_unseen"}, {"kind": "tap", "result": "shot"}]))


class PluginTest(unittest.TestCase):
    def src(self, name: str) -> str:
        return (PLUGIN / name).read_text()

    def test_the_numbers(self) -> None:
        cs = self.src("StrafeDrill.Rhythm.cs")
        for line in (f"RhythmWindow = {R.WINDOW}, RhythmNeed = {R.NEED};", f"RhythmLeadMs = {R.LEAD_MS};",
                     f"TestRhythmWindow = {R.TEST_WINDOW}, TestRhythmNeed = {R.TEST_NEED};",
                     '["rhythm_ms"] = _rhythmMs', "PlayClick(me)"):
            self.assertIn(line, cs)
        self.assertNotIn("Flash(", cs)  # nothing new on the screen
        # two pairs, the last click over before the rep starts, at the widest gap too
        self.assertIn("RhythmClicks = 4;", cs)
        self.assertIn("RhythmAtS = 0.7f;", cs)
        self.assertIn("RhythmEveryS = 0.9f;", cs)
        self.assertIn("PauseS = 2.5f;", self.src("StrafeDrill.cs"))
        self.assertLess(0.7 + 0.9 + (strafelevel.START - R.LEAD_MS) / 1000, 2.5 - 0.5)

    def test_the_other_files_know_it(self) -> None:
        judge = self.src("StrafeDrill.Judge.cs")
        self.assertIn(".Concat(RhythmRow())", judge)
        self.assertLess(judge.index("RhythmStart();"), judge.index("Later(RestS);"))  # the pause's length asks for it
        self.assertLess(judge.index(".Concat(RhythmRow())"), judge.index("RhythmStart();"))
        self.assertIn("Rhythm();", self.src("StrafeDrill.cs"))
        self.assertIn("TapNext() is not { } i", self.src("StrafeDrill.Taps.cs"))
        self.assertIn("_cueAt = now;", self.src("StrafeDrill.Cue.cs"))  # the tick during the rep stays
        model = self.src("Model.cs")  # kept over a hot reload
        for part in ("List<int?>? RhythmLast = null", "_rhythmLast.ToList());", "_rhythmLast = k.RhythmLast?.ToList() ?? new();"):
            self.assertIn(part, model)


if __name__ == "__main__":
    unittest.main()
