"""coach.peekstopcheck: a stop-check rep after a run of moving first shots (PeekReplay.StopCheck.cs)."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekhint, peekjitter, peekstopcheck
from coach.peekstopcheck import (LOGGED, MAX_S, MOVING_AGAIN, NEED, RELEASE_MIN_MS, RULE, STAGED, STILL_S, STILL_SPEED,
                                 TEST_NEED, WINDOW)

PLAIN = {"stop_check": False, "stop_check_s": None, "result": "lost", "moving": False, "won": False, "counted": False}
CHECK = {"stop_check": True, "stop_check_s": 0.41, "result": "won", "moving": False, "won": True, "counted": True}
AGAIN = {"stop_check": True, "stop_check_s": 0.4, "result": MOVING_AGAIN, "moving": True, "won": False, "counted": False}
SRC = (Path(__file__).parents[1] / "plugins/PeekReplay/PeekReplay.StopCheck.cs").read_text()


def ok(reps: list[dict]) -> dict:
    return dict(peekstopcheck.checks(reps))


class ChecksTest(unittest.TestCase):
    def test_a_staged_check_and_a_later_still_one_pass(self) -> None:
        self.assertEqual(ok([PLAIN, AGAIN, CHECK]), {LOGGED: True, RULE: True, STAGED: True})

    def test_a_row_without_the_fields_fails(self) -> None:
        self.assertFalse(ok([])[LOGGED])
        self.assertFalse(ok([{k: v for k, v in PLAIN.items() if k != "stop_check_s"}])[LOGGED])  # an old plugin
        self.assertFalse(ok([{**PLAIN, "stop_check": None}])[LOGGED])
        self.assertFalse(ok([{**PLAIN, "stop_check_s": 0.4}])[LOGGED])  # a hold on a plain rep
        self.assertFalse(ok([{**CHECK, "stop_check_s": None}])[LOGGED])
        self.assertFalse(ok([{**CHECK, "stop_check_s": MAX_S + 1}])[LOGGED])
        self.assertFalse(ok([{**CHECK, "stop_check_s": "x"}])[LOGGED])
        self.assertFalse(ok([{**CHECK, "stop_check_s": True}])[LOGGED])

    def test_moving_again_is_a_moving_check_loss(self) -> None:
        for bad in ({"stop_check": False}, {"moving": False}, {"won": True}, {"counted": True}):
            self.assertFalse(ok([{**AGAIN, **bad}])[RULE], bad)

    def test_a_release_too_soon_after_the_stop_is_on_the_move(self) -> None:
        early = {"moving": False, "stop": "release", "stop_ms": RELEASE_MIN_MS - 64}  # the e2e's: 16 ms at 22.7 u/s
        late = {"moving": False, "stop": "release", "stop_ms": RELEASE_MIN_MS}
        self.assertTrue(ok([{**AGAIN, **early}])[RULE])
        self.assertTrue(ok([{**AGAIN, **early, "stop_ms": None}])[RULE])
        self.assertFalse(ok([{**AGAIN, **late}])[RULE])
        self.assertFalse(ok([{**CHECK, **early}])[RULE])
        self.assertTrue(ok([{**CHECK, **late}])[RULE])
        self.assertFalse(ok([AGAIN, {**CHECK, **early}])[STAGED])
        self.assertTrue(ok([AGAIN, {**CHECK, **late}])[STAGED])

    def test_a_check_rep_never_wins_on_the_move(self) -> None:
        self.assertFalse(ok([{**CHECK, "moving": True}])[RULE])
        self.assertTrue(ok([{**PLAIN, "moving": True, "won": True, "result": "won_moving"}])[RULE])
        self.assertFalse(ok([])[RULE])

    def test_the_staging_needs_a_moving_again_then_a_still_check(self) -> None:
        self.assertFalse(ok([PLAIN, CHECK])[STAGED])
        self.assertFalse(ok([AGAIN])[STAGED])
        self.assertFalse(ok([CHECK, AGAIN, PLAIN])[STAGED])
        self.assertFalse(ok([AGAIN, {**CHECK, "moving": True}])[STAGED])


class PluginTest(unittest.TestCase):
    def test_the_plugin_has_the_same_numbers(self) -> None:
        self.assertIn(f'MovingAgain = "{MOVING_AGAIN}"', SRC)
        self.assertIn(f"CheckStillS = {STILL_S:g}f, CheckSpeed = {STILL_SPEED:g}f, CheckMaxS = {MAX_S:g}f;", SRC)
        self.assertIn(f"(_d.Test ? {TEST_NEED} : {NEED})", SRC)
        first = (Path(__file__).parents[1] / "plugins/PeekReplay/FirstStop.cs").read_text()
        self.assertIn(f"ReleaseMinS = {RELEASE_MIN_MS / 1000:g}f;", first)
        self.assertIn('Class == "moving" || Class == "release" && StopS < ReleaseMinS', first)
        self.assertIn(f"past.Length > {WINDOW} ? past[^{WINDOW}..]", SRC)

    def test_a_check_loss_is_a_loss_for_the_hints_and_the_jitter(self) -> None:
        self.assertIn(MOVING_AGAIN, peekhint.LOSSES)
        self.assertIn(MOVING_AGAIN, peekjitter.LOSSES)
        self.assertIn(f"or {'MovingAgain'};", (Path(__file__).parents[1] / "plugins/PeekReplay/PeekReplay.Miss.cs").read_text())


if __name__ == "__main__":
    unittest.main()
