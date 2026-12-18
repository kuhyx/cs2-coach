"""coach.dmcounter: under "tap" counter-strafes are a hard check, and broken they hold the DM
score under the gate (review 1797520982)."""
from __future__ import annotations

import json
import unittest

from coach import dmcounter as dc
from coach.paths import ROOT


class DmCounterTest(unittest.TestCase):
    def test_check(self) -> None:
        self.assertTrue(dc.check(30.0)["ok"])
        self.assertFalse(dc.check(4.3)["ok"])
        self.assertIsNone(dc.check(None)["ok"])  # no stop from movement: unjudged
        self.assertNotIn("info", dc.check(4.3))

    def test_gate_holds_the_score_under_the_dm_gate(self) -> None:
        dm = next(d for d in json.loads((ROOT / "drills" / "drills.json").read_text())["drills"] if d["id"] == "dm")
        self.assertTrue(dc.KILLS_CAP < dm["target"] and dm["higher"])
        broke, kept = [dc.check(4.3)], [dc.check(40.0)]
        self.assertEqual(dc.gate(36.6, broke), dc.KILLS_CAP)
        self.assertEqual(dc.gate(12.0, broke), 12.0)  # under the gate already
        self.assertEqual(dc.gate(36.6, kept), 36.6)
        self.assertEqual(dc.gate(36.6, [dc.check(None)]), 36.6)
        self.assertIsNone(dc.gate(None, broke))
        self.assertEqual(dc.gate(36.6, [{"what": "bursts past 5 bullets (%)", "ok": False}]), 36.6)  # only counter-strafes

    def test_line(self) -> None:
        self.assertEqual(dc.line({}), "")
        self.assertEqual(dc.line({"stop_to_shot_ms": 112.5, "held_from": 36.6}),
                         "; median stop to shot 112 ms; score 36.6 held at 24.9 (counter-strafed stops under 30.0)")
        self.assertEqual(dc.line({"stop_to_shot_ms": 53, "counter_stop_ms": 40, "release_stop_ms": 61.5}),
                         "; median stop to shot 53 ms (counter 40, release 62)")  # the release stops slide
        self.assertEqual(dc.line({"stop_to_shot_ms": 40, "counter_stop_ms": 40, "release_stop_ms": None}),
                         "; median stop to shot 40 ms (counter 40)")


if __name__ == "__main__":
    unittest.main()
