"""coach.peekduel: each peek rep's damage, the bot's HP at its end and the duel's timing (PeekReplay.Duel.cs)."""
from __future__ import annotations

import unittest

from coach import peekduel, peektest
from test_peektest import LAP1, LAP2, rep


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peekduel.checks(reps) if not ok]


class DuelTest(unittest.TestCase):
    def test_the_e2e_rows_pass(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertIn(peekduel.checks(LAP1)[0][0], dict(peektest.checks([*LAP1, *LAP2])))

    def test_no_rows_fail(self) -> None:
        self.assertEqual(len(failed([])), 4)

    def test_a_missing_or_bad_field_fails(self) -> None:
        first = peekduel.checks(LAP1)[0][0]
        won = rep(1, "won", head=True)
        for bad in ({"dmg_dealt": None}, {"saw_t": -0.1}, {"first_shot_t": None}, {"bot_first_shot_t": "1"}):
            self.assertIn(first, failed([{**won, **bad}]))
        del won["bot_hp_end"]
        self.assertIn(first, failed([won]))
        self.assertIn(first, failed([rep(1, "timeout_afk", first_shot_t=1.0)]))  # no shot, a first shot time

    def test_a_win_leaves_the_bot_dead_after_damage(self) -> None:
        name = peekduel.checks(LAP1)[1][0]
        self.assertIn(name, failed([rep(1, "won", head=True, bot_hp_end=24)]))
        self.assertIn(name, failed([rep(1, "won", head=True, dmg_dealt=0)]))
        self.assertIn(name, failed([rep(1, "lost")]))  # no win at all

    def test_a_loss_logs_the_bots_first_shot(self) -> None:
        self.assertEqual(failed([rep(1, "won", head=True), rep(1, "lost", bot_first_shot_t=None)]),
                         [peekduel.SHOT])

    def test_the_bots_sight_is_seen_once(self) -> None:
        self.assertEqual(failed([rep(1, "won", head=True, saw_t=None)]), ["a rep logged when the bot first saw him"])


if __name__ == "__main__":
    unittest.main()
