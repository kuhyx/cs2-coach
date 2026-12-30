"""coach.verdict: one match report -> plain-words summary, good points, leaks with drills."""
from __future__ import annotations

import unittest

from coach import verdict as V


def match(**kw) -> dict:
    """A match that meets every target; override fields to make leaks."""
    m = {"map": "de_mirage", "kills": 20, "deaths": 15, "hs_pct": 30.0, "adr": 70.0,
         "moving_first_shots_pct": 10.0, "opening_win": 2, "opening_loss": 1, "opening_win_pct": 66.7,
         "untraded_deaths_with_team": 1, "deaths_traded_pct": 50.0,
         "util_dmg_per_round": 8.0, "enemies_flashed_per_round": 0.5, "death_places": {}}
    m.update(kw)
    return m


class HelpersTest(unittest.TestCase):
    def test_map_name(self) -> None:
        self.assertEqual(V.map_name("de_dust2"), "Dust II")
        self.assertEqual(V.map_name("de_thera"), "Thera")
        self.assertEqual(V.map_name(None), "?")

    def test_place_splits_camel_case(self) -> None:
        self.assertEqual(V.place("UpperTunnel"), "Upper Tunnel")
        self.assertEqual(V.place("CT"), "CT")

    def test_ok_respects_direction_and_missing(self) -> None:
        self.assertTrue(V._ok({"adr": 80}, "adr"))
        self.assertFalse(V._ok({"adr": 79.9}, "adr"))
        self.assertTrue(V._ok({"moving_first_shots_pct": 15.0}, "moving_first_shots_pct"))
        self.assertFalse(V._ok({"moving_first_shots_pct": 15.1}, "moving_first_shots_pct"))
        self.assertIsNone(V._ok({"adr": None}, "adr"))
        self.assertIsNone(V._ok({"adr": "80"}, "adr"))
        self.assertIsNone(V._ok({}, "adr"))


class VerdictTest(unittest.TestCase):
    def test_clean_match(self) -> None:
        v = V.verdict(match())
        self.assertEqual(v["summary"], "Mirage, 20-15 ✓")
        self.assertEqual((v["good"], v["bad"]), ([], []))

    def test_good_points(self) -> None:
        v = V.verdict(match(hs_pct=55.4, adr=91.2))
        self.assertEqual(v["good"], ["HS 55% ✓", "ADR 91 ✓"])

    def test_every_leak_in_order(self) -> None:
        m = match(map="de_nuke", kills=10, deaths=18, hs_pct=50.0, moving_first_shots_pct=40.0,
                  opening_win=1, opening_loss=4, opening_win_pct=20.0,
                  untraded_deaths_with_team=5, deaths_traded_pct=22.0,
                  util_dmg_per_round=1.0, enemies_flashed_per_round=0.1,
                  death_places={"Ramp": 1, "Outside": 4, "Heaven": 2})
        v = V.verdict(m)
        self.assertEqual([b["drill"] for b in v["bad"]], ["strafe", "peeks", "timings", "flashes", "peeks"])
        self.assertIn("Moving: 40% > 15%", v["bad"][0]["text"])
        self.assertIn("Openings: 1✓ 4✗", v["bad"][1]["text"])
        self.assertIn("Untraded: 5 (⇄ 22%)", v["bad"][2]["text"])
        self.assertIn("Utility: 1 ✗ · ⚡ 0.10 ✗", v["bad"][3]["text"])
        self.assertEqual(v["bad"][4]["text"], "☠ Outside 4×, Heaven 2×")
        self.assertEqual(v["summary"], "Nuke, 10-18: ✗ Moving +3")

    def test_single_leak_without_aim_lead(self) -> None:
        v = V.verdict(match(moving_first_shots_pct=30.0))
        self.assertEqual(v["summary"], "Mirage, 20-15: ✗ Moving")

    def test_few_openings_say_nothing(self) -> None:
        v = V.verdict(match(opening_win=0, opening_loss=2, opening_win_pct=0.0))
        self.assertEqual(v["bad"], [])

    def test_utility_needs_both_low(self) -> None:
        self.assertEqual(V.verdict(match(util_dmg_per_round=0.0))["bad"], [])

    def test_missing_fields(self) -> None:
        v = V.verdict({"death_places": None})
        self.assertEqual(v["summary"], "?, 0-0 ✓")

    def test_untraded_without_traded_pct(self) -> None:
        m = match(untraded_deaths_with_team=4)
        del m["deaths_traded_pct"]
        self.assertIn("(⇄ 0%)", V.verdict(m)["bad"][0]["text"])


if __name__ == "__main__":
    unittest.main()
