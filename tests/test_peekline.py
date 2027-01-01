"""Two enemies in one line are no wrong target (coach/peekline.py, PeekReplay.Line.cs), [1798832836-1]."""
from __future__ import annotations

import unittest

from coach import peekline, peekother


def rep(k=None, o=None, **kw):
    return {"other": True, "first_target": "killer", "first_off_killer_deg": k, "first_off_other_deg": o} | kw


class Targets(unittest.TestCase):
    def test_killer_nearer(self):
        self.assertEqual(peekline.targets(0.2, 2.7), ("killer",))
        self.assertEqual(peekline.targets(5.0, 5.0), ("killer",))

    def test_clearly_the_other(self):
        self.assertEqual(peekline.targets(44.2, 4.6), ("other",))
        self.assertEqual(peekline.targets(4.1, 2.6), ("other",))  # 1.5 nearer, a float's rounding aside

    def test_in_one_line(self):
        for angles in ((0.4, 0.2), (2.0, 0.1), (9.0, 7.6)):  # near the killer, or not clearly nearer the other
            self.assertEqual(peekline.targets(*angles), ("both", "killer", "other"), angles)


class Checks(unittest.TestCase):
    def ok(self, reps):
        return [ok for _, ok in peekline.checks(reps)]

    def test_names(self):
        self.assertEqual([n for n, _ in peekline.checks([])], [peekline.LOGGED, peekline.RULE, peekline.STAGED])
        self.assertEqual(self.ok([{"result": "lost"}]), [False, False, False])

    def test_good(self):
        reps = [rep(), rep(other=False, first_target=None), rep(0.4, 0.2, first_target="both"), rep(30.0, 2.0, first_target="other"),
                rep(12.0, 1.0, test_line=True)]
        self.assertEqual(self.ok(reps), [True, True, True])

    def test_logged_bad(self):
        bad = rep()
        del bad["first_off_other_deg"]
        for r in (bad, rep(1.0), rep(1.0, 200), rep(True, 1.0), rep(1.0, 2.0, other=False)):
            self.assertFalse(self.ok([r])[0], r)

    def test_rule_bad(self):
        for r in (rep(0.4, 0.2, first_target="me"), rep(0.2, 2.7, first_target="other"), rep(30.0, 2.0, first_target="both")):
            self.assertFalse(self.ok([r])[1], r)

    def test_staged_needs_the_hit_on_the_killer(self):
        self.assertFalse(self.ok([rep(1.0, 2.0, test_line=True, first_target="both")])[2])
        self.assertFalse(self.ok([rep(1.0, 2.0)])[2])

    def test_peekother_takes_both(self):
        r = {"other": True, "first_target": "both", "killer_off_deg": None, "other_first": False, "other_early": False}
        self.assertTrue(peekother.checks([r])[0][1])


if __name__ == "__main__":
    unittest.main()
