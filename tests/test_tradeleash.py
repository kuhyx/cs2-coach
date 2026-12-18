"""He holds his spot until TRADE! (review 1797609737): coach.tradeleash, as TradeDrill.Leash.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradeleash as L
from coach.paths import ROOT


def rep(drift: object = 3.0, resets: object = 0, cue: float = 1.5) -> dict:
    return {"result": "traded", "drift_u": drift, "leash_resets": resets, "cue_s": cue}


class RuleTest(unittest.TestCase):
    def test_the_drawn_cue_takes_the_pushes_off(self) -> None:
        self.assertAlmostEqual(L.drawn_cue_s(rep(100.0, 2, cue=2.6)), 1.6)
        self.assertEqual(L.drawn_cue_s(rep(cue=1.2)), 1.2)
        self.assertEqual(L.drawn_cue_s({"result": "lost", "cue_s": 1.4}), 1.4)   # a row from before
        self.assertEqual(L.drawn_cue_s({"leash_resets": True}), 0)              # no cue, a bool is no count

    def test_the_score_counts_resets_and_reps(self) -> None:
        g = L.leash_score([rep(), rep(90.0, 2), rep(41.0, 1), {"result": "lost"}])
        self.assertEqual(g, {"leash_resets": 3, "leash_reps": 2})
        self.assertEqual(L.leash_score([{"result": "lost"}]), {"leash_resets": None, "leash_reps": None})
        self.assertEqual(T.score([rep()] * 4)["leash_resets"], 0)

    def test_logged_a_reset_exactly_over_the_leash(self) -> None:
        self.assertTrue(L.logged(rep(40.0, 0)))
        self.assertTrue(L.logged(rep(40.1, 1)))
        self.assertFalse(L.logged(rep(40.1, 0)))   # over the leash, never put back
        self.assertFalse(L.logged(rep(12.0, 1)))   # put back while on the spot
        self.assertFalse(L.logged(rep(None, 0)))
        self.assertFalse(L.logged(rep(3.0, None)))
        self.assertFalse(L.logged(rep(3.0, False)))
        self.assertFalse(L.logged(rep(True, 0)))

    def test_checks_the_staged_drift_alone(self) -> None:
        ok = dict(L.checks([rep(100.0, 1, cue=2.4), rep(), rep(0.0)]))
        self.assertEqual(ok, {L.LOGGED: True, L.HELD: True})
        self.assertFalse(dict(L.checks([rep(), rep()]))[L.HELD])                  # no drift staged
        self.assertFalse(dict(L.checks([rep(100.0, 2), rep()]))[L.HELD])          # put back twice
        self.assertFalse(dict(L.checks([rep(100.0, 1), rep(50.0, 1)]))[L.HELD])   # another rep drifted
        self.assertFalse(dict(L.checks([rep(100.0, 1), {"result": "lost"}]))[L.LOGGED])
        self.assertFalse(any(dict(L.checks([])).values()))
        names = dict(T.test_checks([]))
        self.assertIn(L.LOGGED, names)
        self.assertIn(L.HELD, names)
        self.assertIn("leash_resets", T.TEST_FIELDS)


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Leash.cs").read_text()
        self.assertIn(f"LeashU = {L.LEASH_U:g}f;", cs)
        self.assertIn(f"LeashPushS = {L.PUSH_S:g}f;", cs)
        self.assertIn(f"TestDriftU = {L.TEST_DRIFT_U:g}f;", cs)
        self.assertIn('"Hold your spot until TRADE!"', cs)
        self.assertIn('["drift_u"] = _driftU, ["leash_resets"] = _leashResets', cs)
        main = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text()
        self.assertIn(".Concat(LeashRow())", main)
        ready = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Ready.cs").read_text()
        self.assertIn("ResetLeash();", ready)
        self.assertIn("Leash(now);", ready)


if __name__ == "__main__":
    unittest.main()
