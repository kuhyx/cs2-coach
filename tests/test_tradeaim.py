"""The trade drill's "Aim toward" (review 1797865499): coach.tradeaim and the plugin's Model.Aim.cs, TradeDrill.Aim.cs."""
from __future__ import annotations

import unittest

from coach import tradeaim as A
from coach.paths import ROOT

PLUGIN = ROOT / "plugins" / "TradeDrill"


def rep(off: float | None = 60.0, **kw: object) -> dict:
    return {"spot": 3, "lap": 2, "result": "traded", "cue_off_deg": off, "killer_place": "Extended A", "aim": None, **kw}


def said(*reps: dict) -> str | None:
    return A.aimed(list(reps))[-1]


class RuleTest(unittest.TestCase):
    def test_two_reps_off_target_name_the_place_from_lap_two(self) -> None:
        self.assertEqual(said(rep(lap=1), rep(lap=1), rep()), "Extended A")
        self.assertIsNone(said(rep(lap=1), rep(lap=1), rep(lap=1)))         # still the first lap
        self.assertIsNone(said(rep(), rep()))                               # one rep behind it
        self.assertIsNone(said(rep(20.0), rep(), rep()))
        self.assertIsNone(said(rep(), rep(20.0), rep()))
        self.assertIsNone(said(rep(), rep(45.0), rep()))                    # over 45, not at it
        self.assertIsNone(said(rep(), rep(None), rep()))                    # no angle logged
        self.assertEqual(said(rep(20.0), rep(), rep(), rep(10.0)), "Extended A")  # the last 2 before the rep

    def test_each_spot_has_its_own_two(self) -> None:
        self.assertIsNone(said(rep(), rep(spot=4), rep()))
        self.assertEqual(said(rep(), rep(10.0, spot=4), rep(), rep()), "Extended A")

    def test_no_place_no_sentence(self) -> None:
        self.assertIsNone(said(rep(killer_place=""), rep(killer_place=""), rep()))

    def test_a_hinted_or_p250_rep_keeps_its_line(self) -> None:
        self.assertIsNone(said(rep(), rep(), rep(hint=True)))
        self.assertIsNone(said(rep(), rep(), rep(scaffold=True)))

    def test_reps_that_do_not_count_leave_the_two(self) -> None:
        for other in (rep(0.0, result="void"), rep(0.0, result="afk"), rep(0.0, scaffold=True)):
            self.assertEqual(said(rep(), rep(), other, rep()), "Extended A")
        self.assertIsNone(said(rep(), rep(result="void"), rep()))

    def test_the_self_tests_check(self) -> None:
        rows = [rep(), rep(), rep(aim="Extended A")]
        self.assertEqual(A.checks(rows), [(A.CHECK, True)])
        self.assertEqual(A.checks([rep(), rep(), rep()]), [(A.CHECK, False)])          # not said
        self.assertEqual(A.checks([rep(aim="Extended A")]), [(A.CHECK, False)])        # said too soon
        self.assertEqual(A.checks([{"spot": 3, "lap": 1}]), [(A.CHECK, False)])        # an old plugin's row
        self.assertEqual(A.checks([]), [(A.CHECK, False)])


class PluginTest(unittest.TestCase):
    def test_the_rule_is_the_plugins(self) -> None:
        model = (PLUGIN / "Model.Aim.cs").read_text()
        for s in (f"AimOffDeg = {A.AIM_OFF_DEG:g}f;", f"AimLap = {A.AIM_LAP};", f"Repeat(-1f, {A.AIM_REPS} * spots)",
                  "Lap < AimLap", "CueOffs[2 * i] <= AimOffDeg || CueOffs[2 * i + 1] <= AimOffDeg"):
            self.assertIn(s, model + (PLUGIN / "Model.cs").read_text())

    def test_the_wait_says_it_and_the_row_logs_it(self) -> None:
        aim = (PLUGIN / "TradeDrill.Aim.cs").read_text()
        for s in ("_hint || _scaffold ? null : _progress?.AimPlace()", '_d.Console($"Aim toward {_aim}: its last 2 reps started'):
            self.assertIn(s, aim)
        big = (PLUGIN / "TradeDrill.Big.cs").read_text()
        for s in ('_aim is { } aim ? $"Aim toward {aim}" : "Your mate is about to go down"', '["aim"] = _aim'):
            self.assertIn(s, big)
        main = (PLUGIN / "TradeDrill.cs").read_text()
        self.assertIn("Aim();", main)
        self.assertIn('Record(result == "traded", result, _sawS, _cueOff,', (PLUGIN / "TradeDrill.Master.cs").read_text())


if __name__ == "__main__":
    unittest.main()
