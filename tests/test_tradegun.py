"""No cue before his gun can fire (review 1798832249): coach.tradegun, its rule as TradeDrill.Gun.cs."""
from __future__ import annotations

import unittest

from coach import tradeafk
from coach import tradedrill as T
from coach import tradegun as G
from coach import tradeknife as K
from coach import tradeleash as L
from coach.paths import ROOT


def rep(ready: object = 0.8, held: object = 0.0, out: bool = False) -> dict:
    return {"result": "traded", "gun_ready_s": ready, "gun_held_s": held, "gun_out": out}


def staged() -> list[dict]:
    return [rep(), rep(), rep(0.5, 1.4, True), rep()]


class RuleTest(unittest.TestCase):
    def test_the_drawn_cue_takes_the_wait_off(self) -> None:
        self.assertAlmostEqual(L.drawn_cue_s({"cue_s": 3.4, "gun_held_s": 1.4, "leash_resets": 1}), 1.5)
        self.assertEqual(L.drawn_cue_s({"cue_s": 1.4}), 1.4)    # a row from before
        self.assertEqual(G.held_s({"gun_held_s": True}), 0)
        self.assertEqual(G.held_s({"gun_held_s": None}), 0)

    def test_every_cue_after_the_gun_could_fire(self) -> None:
        self.assertTrue(G.ready_ok([rep(0.5), rep(0.48), rep(2)]))
        self.assertFalse(G.ready_ok([rep(0.5), rep(0.3)]))
        self.assertFalse(G.ready_ok([rep(None)]))                # no gun in hand at the cue
        self.assertFalse(G.ready_ok([{"result": "lost"}]))       # an old plugin's row
        self.assertFalse(G.ready_ok([]))

    def test_the_knife_rep_alone_waited(self) -> None:
        self.assertTrue(G.held_ok(staged()))
        self.assertEqual(G.TEST_HELD_S, 1.0)
        self.assertFalse(G.held_ok(staged()[:K.TEST_REP]))                       # too few reps
        self.assertFalse(G.held_ok([rep(), rep(), rep(0.5, 0.2, True)]))         # the cue did not wait
        self.assertFalse(G.held_ok([rep(), rep(), rep(0.5, 1.4)]))               # never seen out
        self.assertFalse(G.held_ok([rep(out=True), rep(), rep(0.5, 1.4, True)]))  # another rep too

    def test_in_the_self_tests_checks(self) -> None:
        self.assertEqual(dict(G.checks(staged())), {G.READY: True, G.HELD: True})
        names = dict(T.test_checks([]))
        self.assertIn(G.READY, names)
        self.assertIn(G.HELD, names)

    def test_a_held_cue_after_an_away_rep_still_counts(self) -> None:
        rows = [rep() for _ in range(tradeafk.TEST_REP)]
        away = {"result": "afk", "why": "idle", "phase": "wait", "traded": False, "idle_s": 8.1, "spot": 1, "run": 1}
        nxt = {**rep(0.5, 1.2), "afk_s": 8.5, "cue_s": 3.0, "spot": 1, "run": 1}
        self.assertTrue(tradeafk.afk_ok([*rows, away, nxt]))


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        d = ROOT / "plugins" / "TradeDrill"
        cs = (d / "TradeDrill.Gun.cs").read_text()
        self.assertIn(f"GunLeadS = {G.LEAD_S:g}f;", cs)
        self.assertIn(f"GunSpreadS = {G.SPREAD_S:g}f;", cs)
        self.assertIn(f"GunCapS = {G.CAP_S:g}f;", cs)
        self.assertIn('["gun_ready_s"] = _gunReadyS', cs)
        self.assertIn('["gun_held_s"]', cs)
        self.assertIn('["gun_out"] = _gunWasOut', cs)
        self.assertIn(".Concat(GunRow())", (d / "TradeDrill.cs").read_text())
        ready = (d / "TradeDrill.Ready.cs").read_text()
        self.assertIn("ResetGun();", ready)
        self.assertIn("HoldForGun(now);", ready)
        self.assertIn('if (_gunOut) return "Gun out";', (d / "TradeDrill.Big.cs").read_text())
        knife = (d / "TradeDrill.Knife.cs").read_text()
        self.assertIn("if (_phase != Phase.Live) return;", knife)
        self.assertIn("TestKnifeAtCue()", knife)


if __name__ == "__main__":
    unittest.main()
