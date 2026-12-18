"""The trade drill's spots near to far (review 1797606066): coach.tradeband, its rule as Model.Band.cs."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from coach import tradeband as B
from coach import tradedrill as T
from coach.paths import ROOT


def spot(outcome: str, dist: object, label: str = "") -> dict:
    return {"label": label, "outcome": outcome, "killer_dist": dist, "me": {"weapon": "weapon_ak47"}}


def rep(band: int, open_: int, traded: bool = False) -> dict:
    return {"result": "traded" if traded else "lost", "traded": traded, "band": band, "open": open_}


class BandTest(unittest.TestCase):
    def test_bands(self) -> None:
        self.assertEqual([B.band(d) for d in (0, 652, 899.9, 900, 1302, 1400, 1401, 2319, None, "x")],
                         [0, 0, 0, 1, 1, 1, 2, 2, 2, 2])

    def test_near_to_far_missed_first_in_a_band(self) -> None:
        ss = [spot("traded", 1584, "a"), spot("died", 231, "b"), spot("missed", 1302, "c"), spot("missed", 839, "d"),
              spot("traded", 1003, "e"), spot("missed", None, "f"), spot("missed", 652, "g"), spot("mate_traded", 155, "h")]
        got = B.banded(ss)
        self.assertEqual([s["label"] for s in got], ["g", "d", "h", "b", "c", "e", "f", "a"])
        self.assertEqual([s["band"] for s in got], [0, 0, 0, 0, 1, 1, 2, 2])

    def test_session_is_banded(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            T.spot_file("de_dust2", Path(d)).write_text(json.dumps([spot("missed", 1500), spot("traded", 300)]))
            s = T.session("de_dust2", folder=Path(d))
        self.assertEqual([x["killer_dist"] for x in s["spots"]], [300, 1500])
        self.assertEqual([x["band"] for x in s["spots"]], [0, 2])
        self.assertEqual(s["bands"], list(B.LABELS))

    def test_the_self_tests_spots_one_band_each(self) -> None:
        got = B.test_spots([spot("missed", 155)] * 4)
        self.assertEqual([B.band(s["killer_dist"]) for s in got], [0, 1, 2, 0])


class CheckTest(unittest.TestCase):
    def test_bands_ok(self) -> None:
        good = [rep(0, 0), rep(0, 0, True), rep(1, 1), {"event": "late_kill"}, rep(1, 1, True), rep(0, 1)]
        self.assertTrue(B.bands_ok(good))
        self.assertFalse(B.bands_ok(good[:2]))  # no farther band served
        self.assertFalse(B.bands_ok([rep(0, 0), rep(1, 1)]))  # opened after a non-trade
        parked = [rep(0, 0) | {"spot": 1}, rep(1, 1) | {"spot": 2}, rep(0, 1) | {"spot": 1, "parked": True}]
        self.assertTrue(B.bands_ok(parked))  # opened after the rep that parked its spot (coach.tradepark)
        self.assertFalse(B.bands_ok([rep(0, 0, True), rep(2, 1)]))  # a band not open yet
        self.assertFalse(B.bands_ok([rep(0, 1), rep(1, 1)]))  # started past the nearest
        self.assertFalse(B.bands_ok([rep(0, 0, True), rep(1, 1, True), rep(0, 0)]))  # closed again
        self.assertFalse(B.bands_ok([rep(0, 0, True), {"result": "lost"}]))  # an older plugin: no band logged
        self.assertFalse(B.bands_ok([]))
        self.assertIn(B.CHECK, dict(T.test_checks([])))
        self.assertIn("band", T.TEST_FIELDS)


class PluginTest(unittest.TestCase):
    def test_the_rule_is_the_plugins(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "Model.Band.cs").read_text()
        self.assertIn(f"Unlock = {B.UNLOCK};", cs)
        self.assertIn("Done(i) || Stage[i] >= Top", cs)  # cleared or parked (Model.Park.cs)
        self.assertIn("if (!Done(i) && Band[i] <= Open)", (ROOT / "plugins" / "TradeDrill" / "Model.cs").read_text())
        main = (ROOT / "plugins" / "TradeDrill" / "TradeDrill.cs").read_text()
        self.assertIn('["band"] = s.Band, ["open"] = open', main)


if __name__ == "__main__":
    unittest.main()
