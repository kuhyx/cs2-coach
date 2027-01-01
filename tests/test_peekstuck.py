"""coach.peekstuck: a bot that never shows up is no timeout_afk (PeekReplay.Stuck.cs); review 1797684756."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekpool, peekstuck
from coach.peekstuck import AFK, AFK_RULE, AGAIN, BOT_STUCK, RULE, STAGED, STUCK_TICKS, stuck

ROOT = Path(__file__).parents[1]
# review 1797684756: spot 9 lap 1, the bot held back 647 times, never seen, he was playing
REVIEW = {"spot": 9, "lap": 1, "saw_t": None, "sight_gt": None, "leashed": 647, "gave_input": True}


def stuck_rep(spot: int = 9, **kw: object) -> dict:
    return {**REVIEW, "spot": spot, "result": BOT_STUCK, "counted": False, "mark_refused": True, **kw}


def ok(reps: list[dict]) -> dict:
    return dict(peekstuck.checks(reps))


class RuleTest(unittest.TestCase):
    def test_the_review_reps_are_stuck(self) -> None:
        self.assertTrue(stuck(REVIEW))
        self.assertTrue(stuck({**REVIEW, "spot": 5, "lap": 2, "leashed": 653}))

    def test_each_part_of_the_rule(self) -> None:
        self.assertFalse(stuck({**REVIEW, "sight_gt": 95.9}))  # he saw the killer's head
        self.assertTrue(stuck({**REVIEW, "saw_t": 0}))  # 1798832836 rep 12: a leftover "saw you" is no matter
        self.assertFalse(stuck({k: v for k, v in REVIEW.items() if k != "sight_gt"}))  # an older row
        self.assertFalse(stuck({**REVIEW, "leashed": STUCK_TICKS}))  # not held back more than 200 times
        self.assertTrue(stuck({**REVIEW, "leashed": STUCK_TICKS + 1}))
        self.assertFalse(stuck({**REVIEW, "leashed": None}))
        self.assertFalse(stuck({**REVIEW, "gave_input": False}))  # no input from him: away
        self.assertFalse(stuck({k: v for k, v in REVIEW.items() if k != "gave_input"}))  # an older row

    def test_it_is_no_try_of_the_spot(self) -> None:
        self.assertIn(BOT_STUCK, peekpool.AWAY)
        self.assertIn(AFK, peekpool.AWAY)

    def test_the_plugin_has_the_same_numbers(self) -> None:
        src = (ROOT / "plugins/PeekReplay/PeekReplay.Stuck.cs").read_text()
        self.assertIn(f"const int StuckTicks = {STUCK_TICKS};", src)
        self.assertIn(f'BotStuck = "{BOT_STUCK}"', src)
        away = (ROOT / "plugins/PeekReplay/PeekReplay.Away.cs").read_text()
        self.assertIn(f'BotStuck => "{peekstuck.TOLD}"', away)  # the result line, in place of the timeout's
        self.assertIn(f'Afk = "{AFK}"', away)


class ChecksTest(unittest.TestCase):
    def test_a_staged_stuck_rep_passes(self) -> None:
        reps = [stuck_rep(), {"spot": 9, "lap": 1, "result": "won", "counted": True}]
        self.assertEqual(ok(reps), {RULE: True, AFK_RULE: True, AGAIN: True, STAGED: True})

    def test_a_counted_or_unheld_stuck_rep_fails_the_rule(self) -> None:
        self.assertFalse(ok([stuck_rep(counted=True)])[RULE])
        self.assertFalse(ok([stuck_rep(leashed=50)])[RULE])
        self.assertFalse(ok([stuck_rep(gave_input=False)])[RULE])

    def test_the_review_rep_logged_afk_fails(self) -> None:
        self.assertFalse(ok([{**REVIEW, "result": AFK, "counted": False}])[AFK_RULE])
        self.assertTrue(ok([{**REVIEW, "result": AFK, "counted": False, "gave_input": False}])[AFK_RULE])

    def test_the_same_spot_comes_again_in_its_lap(self) -> None:
        self.assertFalse(ok([stuck_rep(), {"spot": 4, "lap": 1}, {"spot": 9, "lap": 2}])[AGAIN])
        self.assertTrue(ok([stuck_rep(), {"spot": 4, "lap": 1}, {"spot": 9, "lap": 1}])[AGAIN])
        self.assertTrue(ok([stuck_rep()])[AGAIN])  # the session's last rep: nothing came after it

    def test_no_reps_pass_nothing(self) -> None:
        self.assertEqual(ok([]), {RULE: False, AFK_RULE: False, AGAIN: False, STAGED: False})

    def test_no_stuck_rep_is_not_staged(self) -> None:
        self.assertFalse(ok([{"spot": 1, "result": "won"}])[STAGED])
        self.assertFalse(ok([stuck_rep(mark_refused=False)])[STAGED])  # the staged leftover mark was believed
