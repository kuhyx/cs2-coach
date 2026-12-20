"""coach.peekoff: an off-script duel counts neither way (PeekReplay.Off.cs); review 1797710335."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekoff, peekpool, strafepeek
from coach.peekoff import AGAIN, COUNTED, LEASH_TICKS, MIN_SIGHTS, OFF_SCRIPT, RULE, SIGHT_U, STAGED, duel, off

ROOT = Path(__file__).parents[1]
# review 1797710335: TRamp lap 2, rows 57 and 67: leashed 606 and 350, the fight about 190 u from the usual place
ROW57 = {"spot": 3, "lap": 2, "result": "won", "counted": True, "leashed": 606, "sight_off": 190.0}
ROW67 = {"spot": 3, "lap": 2, "result": "lost", "counted": True, "leashed": 350, "sight_off": 188.0}


def held(spot: int = 3, **kw: object) -> dict:
    return {"spot": spot, "lap": 2, "result": OFF_SCRIPT, "counted": False, "off_was": "won", "leashed": 606, "sight_off": 190.0, **kw}


def ok(reps: list[dict]) -> dict:
    return dict(peekoff.checks(reps))


class RuleTest(unittest.TestCase):
    def test_the_review_rows_are_off_script(self) -> None:
        self.assertTrue(off(ROW57))
        self.assertTrue(off(ROW67))

    def test_each_part_of_the_rule(self) -> None:
        self.assertFalse(off({"leashed": LEASH_TICKS, "sight_off": SIGHT_U}))
        self.assertTrue(off({"leashed": LEASH_TICKS + 1, "sight_off": None}))
        self.assertTrue(off({"leashed": 0, "sight_off": SIGHT_U + 0.1}))
        self.assertFalse(off({"leashed": None, "sight_off": None}))  # an older row, or no median yet
        self.assertFalse(off({"leashed": LEASH_TICKS + 50, "sight_off": 0, "away": ["idle"]}))  # the pulls of a rep he paused are his pause
        self.assertTrue(off({"leashed": 0, "sight_off": SIGHT_U + 1, "away": ["idle"]}))
        self.assertFalse(off({}))

    def test_it_is_a_duel_only(self) -> None:
        for res in ("won", "lost", "won_moving", "spray_miss"):
            self.assertTrue(duel({"result": res}))
        for res in ("timeout_unseen", "timeout_afk", "bot_stuck", OFF_SCRIPT, None):
            self.assertFalse(duel({"result": res}))

    def test_it_is_no_try_of_the_spot(self) -> None:
        self.assertIn(OFF_SCRIPT, peekpool.AWAY)

    def test_its_sight_is_not_the_spots_usual_place(self) -> None:
        rows = [{"label": "a", "result": "won", "sight_at": [1, 2, 3]}, {"label": "a", "result": OFF_SCRIPT, "sight_at": [900, 2, 3]},
                {"label": "a", "result": "timeout_afk", "sight_at": [5, 5, 5]}]
        self.assertEqual(strafepeek.sights(rows, "a"), [[1, 2, 3]])

    def test_the_plugin_has_the_same_numbers(self) -> None:
        src = (ROOT / "plugins/PeekReplay/PeekReplay.Off.cs").read_text()
        self.assertIn(f"const int OffLeashTicks = {LEASH_TICKS};", src)
        self.assertIn(f"const double OffSightU = {SIGHT_U:g};", src)
        self.assertIn(f"const int OffMinSights = {MIN_SIGHTS};", src)
        self.assertIn(f'OffScript = "{OFF_SCRIPT}"', src)
        self.assertIn(f'"{peekoff.TOLD}: ', src)
        away = (ROOT / "plugins/PeekReplay/PeekReplay.Away.cs").read_text()
        self.assertIn("OffScript => OffText()", away)  # the result line, in place of the duel's
        stuck = (ROOT / "plugins/PeekReplay/PeekReplay.Stuck.cs").read_text()
        self.assertIn("result is Afk or BotStuck or OffScript", stuck)  # no try: Progress and the next rep skip it


class ChecksTest(unittest.TestCase):
    def test_a_staged_off_script_rep_passes(self) -> None:
        reps = [held(), {"spot": 3, "lap": 2, "result": "won", "counted": True, "leashed": 4, "sight_off": 12.0}]
        self.assertEqual(ok(reps), {RULE: True, COUNTED: True, AGAIN: True, STAGED: True})

    def test_a_counted_or_unheld_rep_fails_the_rule(self) -> None:
        self.assertFalse(ok([held(counted=True)])[RULE])
        self.assertFalse(ok([held(leashed=40, sight_off=20.0)])[RULE])
        self.assertFalse(ok([held(off_was=None)])[RULE])

    def test_the_review_rows_counted_fail(self) -> None:
        self.assertFalse(ok([ROW57, ROW67])[COUNTED])
        self.assertTrue(ok([{**ROW57, "result": "timeout_hit", "counted": False}, held()])[COUNTED])
        self.assertTrue(ok([held()])[COUNTED])

    def test_the_same_spot_comes_again_in_its_lap(self) -> None:
        self.assertFalse(ok([held(), {"spot": 4, "lap": 2}, {"spot": 3, "lap": 3}])[AGAIN])
        self.assertTrue(ok([held(), {"spot": 4, "lap": 2}, {"spot": 3, "lap": 2}])[AGAIN])
        self.assertTrue(ok([held()])[AGAIN])

    def test_no_reps_pass_nothing(self) -> None:
        self.assertEqual(ok([]), {RULE: False, COUNTED: False, AGAIN: False, STAGED: False})

    def test_no_off_script_rep_is_not_staged(self) -> None:
        self.assertFalse(ok([{"spot": 1, "result": "won", "counted": True}])[STAGED])


if __name__ == "__main__":
    unittest.main()
