"""The trade drill's swing point (review 1797609737): coach.tradeswing, the rows plugins/TradeDrill/Swing.cs gives."""
from __future__ import annotations

import re
import unittest

from coach import tradedrill as T
from coach import tradeswing as S
from coach.paths import ROOT


def rep(spot: int, result: str, saw: float | None, los: bool | None, u: float | None) -> dict:
    return {"spot": spot, "label": f"s{spot}", "result": result, "saw_s": saw, "los_from_start": los, "swing_u": u}


class SightTest(unittest.TestCase):
    def test_saw_s_per_spot_with_its_swing(self) -> None:
        reps = [rep(2, "missed_unseen", None, False, 120), rep(1, "traded", 0.4, True, 0), rep(2, "traded", 2.5, False, 120),
                rep(2, "traded", 1.9, False, 120), {"spot": 3, "result": "lost"}, rep(1, "lost", 0.6, True, 0)]
        got = S.sight(reps)
        self.assertEqual([g["spot"] for g in got], [1, 2])  # a row before the plugin logged sight: left out
        self.assertEqual(got[1], {"spot": 2, "label": "s2", "reps": 3, "unseen": 1, "los_from_start": False,
                                  "swing_u": 120, "saw_s": 2.2})
        self.assertEqual((got[0]["saw_s"], got[0]["swing_u"], got[0]["unseen"]), (0.5, 0, 0))
        self.assertEqual(S.sight([rep(2, "lost", None, None, None), {"spot": None, "los_from_start": True}])[0]["spot"], 2)
        self.assertEqual(T.score(reps)["spot_sight"], got)

    def test_fine(self) -> None:
        self.assertTrue(S.fine({"los_from_start": True, "swing_u": 0}))
        self.assertFalse(S.fine({"los_from_start": True, "swing_u": 30}))
        self.assertTrue(S.fine({"los_from_start": False, "swing_u": 120}))
        self.assertTrue(S.fine({"los_from_start": False, "swing_u": None}))  # none within 250 u
        self.assertFalse(S.fine({"los_from_start": False, "swing_u": 900}))
        self.assertFalse(S.fine({"los_from_start": False, "swing_u": True}))
        self.assertFalse(S.fine({"los_from_start": None, "swing_u": None}))  # no trace on the server

    def test_checks(self) -> None:
        probe = {"event": "swing_probe", "label": "Bombsite A", "los_from_start": False, "swing_u": 96}
        ok = dict(S.checks([rep(1, "traded", 0.4, True, 0), probe, probe | {"los_from_start": True, "swing_u": 0}]))
        self.assertTrue(all(ok.values()))
        bad = dict(S.checks([rep(1, "traded", 0.4, None, None), probe | {"swing_u": None}]))
        self.assertFalse(any(bad.values()))
        self.assertFalse(any(dict(S.checks([])).values()))
        self.assertIn(S.PROBED, dict(T.test_checks([])))
        self.assertIn("swing_u", T.TEST_FIELDS)

    def test_probes(self) -> None:
        real = [{"label": "a", "me": {"pos": [1, 2, 3]}, "killer": {"pos": [4, 5, 6]}}, {"me": {"pos": [0, 0, 0]}, "killer": {"pos": [1, 1, 1]}}]
        self.assertEqual(S.probes(real), [{"label": "a", "me": [1, 2, 3], "killer": [4, 5, 6]},
                                          {"label": "", "me": [0, 0, 0], "killer": [1, 1, 1]}])


class PluginTest(unittest.TestCase):
    def test_the_constants_are_the_plugins(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "Swing.cs").read_text()
        self.assertIn(f"Grid = {S.GRID_U:g}f, MaxU = {S.MAX_U:g}f;", cs)
        rows = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.Swing.cs").read_text()
        self.assertTrue(re.search(r'\["los_from_start"\] = l\.Los, \["swing_u"\]', rows))
        self.assertIn('["event"] = "swing_probe"', rows)
