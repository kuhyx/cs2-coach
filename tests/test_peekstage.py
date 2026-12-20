"""coach.peekstage: the peek drill's stage ladder (plugins/PeekReplay/Stage.cs), its self-test checks and score."""
from __future__ import annotations

import re
import unittest

from coach import peekreplay, peekstage, peektest
from coach.paths import ROOT

STAGE_CS = (ROOT / "plugins" / "PeekReplay" / "Stage.cs").read_text()


def rep(spot: int, stage: int, win: bool, moved: int = 0, **kw) -> dict:
    return {"spot": spot, "result": "won" if win else "lost", "won": win, "head_first": win or None, "stage": stage,
            "stage_moved": moved, "stage_win": win, "counted": win and stage == peekstage.TOP, **kw}


class Constants(unittest.TestCase):
    def test_match_the_plugin(self) -> None:
        self.assertIn(f"Top = {peekstage.TOP}, DropReps = {peekstage.DROP_REPS}, RaiseWins = {peekstage.RAISE_WINS}, "
                      f"RaiseReps = {peekstage.RAISE_REPS};", STAGE_CS)
        self.assertEqual(float(re.search(r"LowReactX = ([\d.]+)f", STAGE_CS)[1]), peekstage.LOW_REACT_X)


class Ladder(unittest.TestCase):
    RAISED = [rep(3, 0, False, killer_helmet=False), rep(3, 0, True, killer_helmet=False),
              rep(3, 0, True, 1, killer_helmet=False), rep(3, 1, True, killer_helmet=True)]

    def test_a_low_spot_goes_up_after_2_wins_in_3(self) -> None:
        self.assertEqual(dict(peekstage.checks([rep(1, 1, True), *self.RAISED])),
                         {peekstage.STAGED: True, peekstage.RULE: True})

    def test_6_reps_with_no_win_go_down(self) -> None:
        down = [rep(2, 1, False)] * 5 + [rep(2, 1, False, -1), rep(2, 0, False)]
        self.assertTrue(peekstage.ladder_ok([*down, {"spot": 2, "result": "timeout_afk"}, rep(2, 0, True),
                                             rep(2, 0, True, 1), rep(2, 1, False)]))
        self.assertTrue(peekstage.ladder_ok([rep(2, 0, False)] * 7))  # no stage below 0
        self.assertFalse(peekstage.ladder_ok([rep(2, 1, False)] * 6))  # the 6th not stepped down

    def test_off_the_rule_fails(self) -> None:
        self.assertFalse(peekstage.ladder_ok([]))
        self.assertFalse(peekstage.ladder_ok([rep(1, 0, True), rep(1, 0, True)]))  # not raised
        self.assertFalse(peekstage.ladder_ok([*self.RAISED[:3], rep(3, 0, True)]))  # raised, still logged low
        self.assertFalse(peekstage.ladder_ok([{**self.RAISED[1], "counted": True}]))  # a low win counted
        self.assertFalse(peekstage.ladder_ok([{"spot": 1, "result": "won", "won": True}]))  # an older plugin

    def test_staged_needs_no_helmet_and_a_raise(self) -> None:
        self.assertFalse(dict(peekstage.checks(self.RAISED[:2]))[peekstage.STAGED])
        no_helmet = [{**r, "killer_helmet": True} for r in self.RAISED]
        self.assertFalse(dict(peekstage.checks(no_helmet))[peekstage.STAGED])

    def test_a_low_win_counted_breaks_peektest_counted(self) -> None:
        name = "only head-first or one-shot wins counted, the first shot not moving, no hint"
        low = {**self.RAISED[1], "counted": True}
        self.assertFalse(dict(peektest.checks([low]))[name])
        self.assertTrue(dict(peektest.checks([self.RAISED[1], self.RAISED[3]]))[name])


class Score(unittest.TestCase):
    def test_head_first_pct_over_the_top_reps(self) -> None:
        reps = [rep(1, 1, True), rep(1, 1, False), rep(2, 0, True), rep(2, 0, True, 1), {"spot": 3, "result": "won", "won": True,
                                                                                        "head_first": True}]
        out = peekreplay.score(reps + [{"event": "timeup"}])
        self.assertEqual((out["reps"], out["head_first"], out["head_first_pct"]), (5, 2, 66.7))  # no "stage": the top
        self.assertEqual((out["low_reps"], out["low_head_first"]), (2, 2))
        self.assertEqual(peekstage.stage({"stage": None}), peekstage.TOP)


if __name__ == "__main__":
    unittest.main()
