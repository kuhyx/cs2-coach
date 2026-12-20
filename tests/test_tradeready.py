"""The trade drill's first rep waits for him (review 1797609176): coach.tradeready, as TradeDrill.Ready.cs."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradeready as R
from coach.paths import ROOT


def rep(ready: object = None) -> dict:
    return {"result": "traded", "ready_s": ready}


class RuleTest(unittest.TestCase):
    def test_the_first_rep_alone_waited(self) -> None:
        self.assertTrue(R.ready_ok([rep(2.02), rep(), rep()]))
        self.assertTrue(R.ready_ok([rep(2)]))
        self.assertFalse(R.ready_ok([]))
        self.assertFalse(R.ready_ok([rep(), rep()]))           # no wait (an old plugin: no field either)
        self.assertFalse(R.ready_ok([{"result": "lost"}]))
        self.assertFalse(R.ready_ok([rep(1.2)]))               # the cue clock before his input + 1.5 s
        self.assertFalse(R.ready_ok([rep(3.5)]))               # waited far longer than the test bot's input
        self.assertFalse(R.ready_ok([rep(2.0), rep(2.0)]))     # a later rep waited too
        self.assertIn(R.CHECK, dict(T.test_checks([])))
        self.assertIn("ready_s", T.TEST_FIELDS)


class PluginTest(unittest.TestCase):
    def test_the_plugins_rule(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Ready.cs").read_text()
        self.assertIn(f"ReadyS = {R.READY_S:g}f;", cs)
        self.assertIn(f"TestInputS = {R.TEST_INPUT_S:g}f;", cs)
        main = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text()
        self.assertIn('return "Ready: move to start";', (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Big.cs").read_text())
        self.assertIn('["ready_s"] = _readyS', main)
        self.assertIn("Arm(Server.CurrentTime);", main)


if __name__ == "__main__":
    unittest.main()
