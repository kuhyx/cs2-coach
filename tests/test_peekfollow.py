"""coach.peekfollow: a pistol head hit that leaves the bot alive is followed up (PeekReplay.Follow.cs)."""
from __future__ import annotations

import unittest

from coach import peekfollow, peekjitter, peekpistol, peektest, review
from slowrow import slow
from test_peektest import FOLLOW, LAP1, LAP2, rep

USP = {"weapon": "weapon_usp_silencer", "head_first": True, "bot_hp_after": 30}
NO = rep(3, peekfollow.NO, **USP, followup_s=0.62)  # the real rule: a USP head hit, the next shot too late


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peekfollow.checks(reps) if not ok]


class ChecksTest(unittest.TestCase):
    def test_the_e2e_rows_pass(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertEqual(failed([*LAP1, *LAP2, NO, rep(3, peekfollow.NO, **USP)]), [])  # a real one, none after
        self.assertIn(peekfollow.STAGED, dict(peektest.checks([*LAP1, *LAP2])))
        self.assertTrue({peekfollow.STAGED, peekpistol.SPAMMED} <= set(peektest.MANY_REPS))  # lap 1 alone may have none
        self.assertNotIn(peekfollow.STAGED, dict(peektest.checks(LAP1, more_maps=True)))
        self.assertIn(peekfollow.NO, peektest.LOSSES)

    def test_no_rows_or_no_staged_rep_fail(self) -> None:
        self.assertEqual(failed([]), [peekpistol.LOGGED, peekpistol.SPAMMED, peekfollow.LOGGED, peekfollow.STAGED,
                                       peekfollow.SLOW_RULE, peekfollow.SLOW_STAGED])
        self.assertIn(peekfollow.STAGED, failed(LAP1))

    def test_the_rows_must_log_the_follow_up(self) -> None:
        ok = rep(2, "lost", **USP, followup_s=0.31)  # followed up in time, still lost: no no_followup
        self.assertNotIn(peekfollow.LOGGED, failed([*LAP1, *LAP2, ok]))
        for bad in ({"bot_hp_after": -1}, {"followup_s": 0.2},  # missing, or a follow-up with no head hit
                    {"bot_hp_after": 0, "head_first": True, "followup_s": None}, {"bot_hp_after": 30, "head_first": False},
                    {"bot_hp_after": True, "head_first": True}, {"bot_hp_after": 30, "head_first": True, "followup_s": 0},
                    {"bot_hp_after": 30, "head_first": True, "followup_s": "0.3"}):
            row = {k: v for k, v in rep(1, "won", head=True).items() if k not in bad or bad[k] != -1} | \
                {k: v for k, v in bad.items() if v != -1}
            self.assertIn(peekfollow.LOGGED, failed([*LAP1, *LAP2, row]), bad)
        for late in (None, 0.46):  # a pistol rep lost with no follow-up in time should have been no_followup
            self.assertIn(peekfollow.LOGGED, failed([*LAP1, *LAP2, rep(2, "lost", **USP, followup_s=late)]), late)
        rifle = rep(2, "lost", **USP | {"weapon": "weapon_ak47"}, followup_s=None)  # only pistol spots
        self.assertNotIn(peekfollow.LOGGED, failed([*LAP1, *LAP2, rifle]))

    def test_every_no_followup_was_a_late_head_hit_and_a_loss(self) -> None:
        staged = rep(1, peekfollow.NO, 2, **FOLLOW)
        for bad in ({"followup_s": 0.45}, {"head_first": False}, {"bot_hp_after": None}, {"bot_hp_after": 0},
                    {"won": True}, {"counted": True}, {"test_follow": False}):
            self.assertIn(peekfollow.STAGED, failed([*LAP1, *LAP2, staged | bad]), bad)
        self.assertEqual(failed([*LAP1, *LAP2, staged | {"followup_s": 0.46}]), [])


class SlowWinTest(unittest.TestCase):
    """A pistol win with a follow-up over 0.45 s is won_slow_followup, not counted (idea 1797684756-2)."""

    def test_the_staged_slow_win_passes(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertIn(peekfollow.SLOW_STAGED, peektest.MANY_REPS)
        self.assertNotIn(peekfollow.SLOW_STAGED, dict(peektest.checks(LAP1, more_maps=True)))
        self.assertIn(peekfollow.SLOW, peektest.LOSSES)
        self.assertIn(peekfollow.SLOW, peekjitter.LOSSES)
        self.assertIn(peekfollow.SLOW, review.FAIL)

    def test_no_staged_slow_win_fails(self) -> None:
        self.assertIn(peekfollow.SLOW_STAGED, failed(LAP1))
        self.assertIn(peekfollow.SLOW_STAGED, failed([*LAP1, *LAP2[:-1], slow(rep, 3) | {"test_slow": False}]))

    def test_a_slow_pistol_win_must_be_won_slow_and_not_counted(self) -> None:
        late = rep(1, "won", 2, True, **USP, followup_s=0.46)  # counted: the rule was not enforced
        self.assertIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, late]))
        self.assertIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, slow(rep) | {"counted": True}]))
        self.assertIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, slow(rep) | {"head_first": False}]))
        self.assertIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, slow(rep) | {"followup_s": 0.45}]))  # in time: a normal win
        self.assertNotIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, rep(1, "won", 2, True, **USP, followup_s=0.45)]))
        self.assertNotIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, rep(1, "won", 2, True, **USP | {"weapon": "weapon_ak47"}, followup_s=0.9)]))
        for stays in ("won_moving", "won_exposed"):  # a moving or exposed win stays that
            self.assertNotIn(peekfollow.SLOW_RULE, failed([*LAP1, *LAP2, rep(1, stays, 2, True, **USP, followup_s=0.9)]))
        self.assertIn(peekfollow.SLOW_RULE, failed([]))


class ScoreTest(unittest.TestCase):
    def test_the_median_follow_up_of_the_pistol_reps(self) -> None:
        rows = [rep(1, "won", **USP, followup_s=0.2, t=100), rep(1, "won", **USP, followup_s=0.3, t=110),
                rep(2, "lost", **USP, followup_s=0.4, t=120), NO | {"t": 130}, rep(3, "won", **USP, followup_s=None, t=140),
                rep(4, "won", **USP | {"weapon": "weapon_ak47"}, followup_s=0.9, t=150),  # no pistol
                rep(1, "timeout_afk", **USP, followup_s=5.0, t=160), {"event": "timeup", "t": 170, "cleared": 1, "spots": 4}]
        g = peekfollow.score(rows)
        self.assertEqual((g["followup_s"], g["head_hits_alive"], g["no_followup"]), (0.35, 5, 1))
        self.assertEqual(g["reps"], 6)  # coach.peekreplay.score's own fields
        g = peekfollow.score(rows, [(95.0, 112.0)], slack=0)  # inside the drill windows only
        self.assertEqual((g["followup_s"], g["head_hits_alive"], g["no_followup"]), (0.25, 2, 0))
        g = peekfollow.score([rep(1, "won", t=100)])
        self.assertEqual((g["followup_s"], g["head_hits_alive"], g["no_followup"]), (None, 0, 0))


if __name__ == "__main__":
    unittest.main()
