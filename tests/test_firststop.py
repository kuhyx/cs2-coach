"""coach.firststop: FirstStop's counter rule, the tap tied to the last stop, not the shot [1797867216-0]."""
from __future__ import annotations

import re
import unittest

from coach import firststop as F
from coach.paths import ROOT

SRC = (ROOT / "plugins" / "PeekReplay" / "FirstStop.cs").read_text()


class ChecksTest(unittest.TestCase):
    def test_every_rep_with_a_shot_says_the_rule_held(self) -> None:
        ok = {"stop": "counter", F.FIELD: True}
        self.assertEqual(F.checks([ok, {"stop": None}]), [(F.RULE, True)])
        self.assertFalse(dict(F.checks([]))[F.RULE])
        self.assertFalse(dict(F.checks([{"stop": None}]))[F.RULE])  # no first shot
        self.assertFalse(dict(F.checks([ok, {"stop": "still", F.FIELD: False}]))[F.RULE])
        self.assertFalse(dict(F.checks([{"stop": "still"}]))[F.RULE])  # an old plugin


class PluginTest(unittest.TestCase):
    def test_a_tap_of_the_last_stop_is_counter_before_still(self) -> None:
        rule = re.sub(r"\s+", " ", SRC[SRC.index("Class = speed"):SRC.index("StopS = Class")])
        self.assertEqual(rule, 'Class = speed > limit ? "moving" : _fastAt - _tapAt <= CounterS ? "counter" '
                               ': _fastAt is not { } f || now - f > HistS ? "still" : "release"; ')
        self.assertNotIn("now - _tapAt", SRC)  # no longer the time from the tap to the shot

    def test_the_rows_replay(self) -> None:
        self.assertIn(f'["{F.FIELD}"] = RuleOk', SRC)
        self.assertIn('RuleOk = Replay(true) == "counter" && Replay(false) == "still" && Again() == "release";', SRC)
        replay = SRC[SRC.index("static string? Replay"):SRC.index("static string? Again")]
        self.assertIn("f.Sample(250, 0, 0, tap ? PlayerButtons.Back : 0, 100, 0.1f);", replay)  # the last fast tick
        self.assertIn("f.Fire(0, 100, 0.5f);", replay)  # 0.4 s after it


if __name__ == "__main__":
    unittest.main()
