"""coach.peekpistol: a pistol at range is one tap, then the reset (PeekReplay.Pistol.cs)."""
from __future__ import annotations

import unittest

from coach import peekpistol, peektest
from test_peektest import LAP1, LAP2, SPAM, rep

USP = rep(3, peekpistol.SPAM, my_hits=0, weapon="weapon_usp_silencer", dist=780.0, tap_gap_ms=170)  # the real rule


def failed(reps: list[dict]) -> list[str]:
    return [n for n, ok in peekpistol.checks(reps) if not ok]


class PistolTest(unittest.TestCase):
    def test_the_e2e_rows_pass(self) -> None:
        self.assertEqual(failed([*LAP1, *LAP2]), [])
        self.assertIn(peekpistol.SPAMMED, dict(peektest.checks([*LAP1, *LAP2])))
        self.assertIn(peekpistol.SPAMMED, peektest.MANY_REPS)  # lap 1 alone may have none
        self.assertNotIn(peekpistol.SPAMMED, dict(peektest.checks(LAP1, more_maps=True)))

    def test_no_rows_or_no_taps_fail(self) -> None:
        self.assertEqual(failed([]), [peekpistol.LOGGED, peekpistol.SPAMMED])
        self.assertEqual(failed([rep(1, "won", head=True, shots=1, tap_gap_ms=None)]), [peekpistol.LOGGED, peekpistol.SPAMMED])

    def test_tap_gap_is_logged_by_the_shots(self) -> None:
        self.assertEqual(failed([USP, rep(1, "timeout_afk")]), [])  # no shot: null
        self.assertEqual(failed([USP, rep(1, "won", head=True, tap_gap_ms=None)]), [peekpistol.LOGGED])  # 2 shots, none logged
        self.assertEqual(failed([USP, rep(1, "won", head=True, tap_gap_ms=True)]), [peekpistol.LOGGED])
        self.assertEqual(failed([USP, rep(1, "won", head=True, shots=1)]), [peekpistol.LOGGED])  # 1 shot logged one

    def test_spam_is_a_pistol_at_range_too_soon_with_no_hit(self) -> None:
        self.assertEqual(failed([USP]), [])
        for bad in ({"weapon": "weapon_ak47"}, {"dist": 550.0}, {"tap_gap_ms": 320}, {"my_hits": 1}, {"counted": True},
                    {"won": True}):
            self.assertEqual(failed([USP | bad]), [peekpistol.SPAMMED], bad)
        self.assertEqual(failed([USP | {"shots": 1, "tap_gap_ms": None}, USP]), [peekpistol.SPAMMED])  # one shot: no spam
        self.assertEqual(failed([USP | {"shots": 3, "tap_gap_ms": 320}]), [])  # 3 shots: the last gap was the spam
        self.assertEqual(failed([SPAM]), [])  # the staged rep: a rifle, any range
        self.assertEqual(failed([SPAM | {"test_pistol": False}]), [peekpistol.SPAMMED])
