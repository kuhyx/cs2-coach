"""coach.peekheld: a held CZ trigger is one tap, not two (PeekReplay.Held.cs), idea 1797710335-4."""
from __future__ import annotations

import unittest
from pathlib import Path

from coach import peekheld, peekjitter, peekpool, peektest, review
from test_peektest import HELD_LOSS, HELD_WON, LAP1, LAP2, rep

CZ = {"weapon": "weapon_cz75a", "head_first": True, "bot_hp_after": 30}
CZ_HELD = rep(2, "won", 2, True, **CZ, followup_s=0.1, held_auto=True)
SRC = Path(__file__).resolve().parent.parent / "plugins" / "PeekReplay"


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peekheld.checks(reps) if not ok]


class ChecksTest(unittest.TestCase):
    def test_the_e2e_rows_pass(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertTrue(set(peekheld.MANY) <= set(peektest.MANY_REPS))
        self.assertNotIn(peekheld.WON, dict(peektest.checks(LAP1, more_maps=True)))
        self.assertEqual(failed([*LAP1, *LAP2, CZ_HELD]), [])  # a real CZ rep

    def test_no_rows_or_no_staged_rep_fail(self) -> None:
        self.assertEqual(failed([]), [peekheld.LOGGED, peekheld.RULE, peekheld.WON, peekheld.LOST])
        self.assertEqual(failed(LAP1), [peekheld.WON, peekheld.LOST])
        self.assertEqual(failed([*LAP1, *LAP2, *[r for r in LAP2 if r is not HELD_WON]]), [])
        self.assertEqual(failed([r for r in [*LAP1, *LAP2] if r is not HELD_WON]), [peekheld.WON])
        self.assertEqual(failed([r for r in [*LAP1, *LAP2] if r is not HELD_LOSS]), [peekheld.LOST])

    def test_a_held_win_counts_as_any_win(self) -> None:  # e2e 3adef09: the staged held win was hinted
        rest = [r for r in [*LAP1, *LAP2] if r is not HELD_WON]
        for low in ({"hint": True}, {"stage": 0}):
            self.assertEqual(failed([*rest, HELD_WON | low | {"counted": False}]), [], low)
            self.assertEqual(failed([*rest, HELD_WON | low]), [peekheld.WON], low)
        self.assertEqual(failed([*rest, HELD_WON | {"counted": False}]), [peekheld.WON])

    def test_every_row_logs_it(self) -> None:
        bare = {k: v for k, v in rep(2, "won", 2, True).items() if k != "held_auto"}
        self.assertEqual(failed([*LAP1, *LAP2, bare]), [peekheld.LOGGED, peekheld.RULE])

    def test_held_only_after_a_near_head_hit(self) -> None:
        for bad in ({"followup_s": 0.2}, {"followup_s": None}, {"bot_hp_after": None}, {"test_held": True, "followup_s": 0.4}):
            self.assertIn(peekheld.RULE, failed([*LAP1, *LAP2, CZ_HELD | bad]), bad)
        self.assertEqual(failed([*LAP1, *LAP2, CZ_HELD | {"test_held": True, "followup_s": 0.3}]), [])
        for ok in ({"swapped": True}, {"weapon": "weapon_ak47"}, {"followup_s": 0.13}, {"bot_hp_after": None}):  # no held CZ tap
            self.assertEqual(failed([*LAP1, *LAP2, CZ_HELD | {"held_auto": False} | ok]), [], ok)

    def test_a_cz_rep_with_a_near_follow_up_was_held(self) -> None:
        self.assertIn(peekheld.RULE, failed([*LAP1, *LAP2, CZ_HELD | {"held_auto": False}]))
        self.assertIn(peekheld.RULE, failed([*LAP1, *LAP2, rep(2, "held_auto", 2, held_auto=False)]))  # a held loss says so

    def test_a_held_loss_is_a_loss_never_counted(self) -> None:
        for bad in ({"counted": True}, {"won": True}, {"held_auto": False}):
            self.assertIn(peekheld.RULE, failed([*LAP1, *LAP2, HELD_LOSS | bad]), bad)


class WiringTest(unittest.TestCase):
    def test_held_auto_is_a_loss_everywhere(self) -> None:
        self.assertIn(peekheld.HELD, peekjitter.LOSSES)
        self.assertIn(peekheld.HELD, peektest.LOSSES)
        self.assertIn(peekheld.HELD, review.FAIL)

    def test_the_plugin_has_the_rule(self) -> None:
        held = (SRC / "PeekReplay.Held.cs").read_text()
        self.assertIn(f"const float HeldS = {peekheld.HELD_S}f", held)
        self.assertIn(f"const float TestHeldS = {peekheld.TEST_HELD_S:.2f}f", held)
        self.assertIn(f'const string HeldLoss = "{peekheld.HELD}"', held)
        self.assertIn('"cz75a"', held)
        self.assertIn('_testHeldWin && result == "won"', held)  # a staged rep that ended otherwise is staged again (e2e, 2026-12-22)
        self.assertIn("!_testHeldWin && result == HeldLoss", held)
        self.assertIn("CommitSuicide", held)  # the staged loss dies even if no killer hit lands (e2e 3adef09)
        for file, line in (("Follow.cs", "if (HeldLost() is { } held) return held;"), ("Miss.cs", "or HeldLoss or"),
                           ("Away.cs", "HeldLoss => \"CZ: tap, don't hold\","), ("Pistol.cs", "HeldShot(me, now);"),
                           ("Duel.cs", "result is NoFollowup or HeldLoss ? null")):
            self.assertIn(line, (SRC / f"PeekReplay.{file}").read_text(), file)


class PoolTest(unittest.TestCase):
    """A win after a held trigger counts but rests no spot (coach.peekpool)."""

    def test_a_held_win_is_not_clean(self) -> None:
        won = [{"label": "S0", "result": "won", "counted": True}] * 2
        held = {"label": "S0", "result": "won", "counted": True, "held_auto": True}
        self.assertTrue(peekpool.clean(won, "S0", 2))
        self.assertFalse(peekpool.clean([*won, held], "S0", 2))
        self.assertTrue(peekpool.kept(held | {"held_auto": False}))
        self.assertFalse(peekpool.kept(held | {"counted": False}))
        self.assertEqual(peekpool.why([held]), "won with a held CZ trigger")
        self.assertEqual(peekpool.why([held | {"counted": False, "result": "held_auto"}]), "lost")
