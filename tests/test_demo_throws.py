"""coach.throws: his grenade throws paired with their bursts."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import throws as T

ME, OTHER = "76561190000000001", "76561190000000011"


def fire(tick: int, weapon: str, who: str = ME, x: float = 10.0, team: float | None = 2, place="TSpawn") -> dict:
    return {"tick": tick, "total_rounds_played": 1, "user_steamid": who, "weapon": weapon, "user_X": x,
            "user_Y": 20.0, "user_Z": 30.0, "user_yaw": 90.04, "user_pitch": -10.0, "user_velocity_X": 1.0,
            "user_velocity_Y": float("nan"), "user_velocity_Z": 0.0, "user_team_num": team, "user_last_place_name": place}


def burst(tick: int, x: float, who: str = ME) -> dict:
    return {"tick": tick, "user_steamid": who, "x": x, "y": 2.0, "z": 3.0}


EVENTS = {
    "smokegrenade_detonate": pd.DataFrame([burst(200, 500.0), burst(150, 400.0), burst(120, 9.0, OTHER),
                                           burst(5000, 600.0)]),
    "inferno_startburn": pd.DataFrame([burst(400, 700.0)]),
    "flashbang_detonate": pd.DataFrame(),                              # none in this demo
    "hegrenade_detonate": pd.DataFrame({"tick": [1]}),                 # no steamid column
}


class BurstsTest(unittest.TestCase):
    def test_his_bursts_in_order(self) -> None:
        b = T.bursts(EVENTS, ME)
        self.assertEqual(b["smokegrenade_detonate"], [(150, [400.0, 2.0, 3.0]), (200, [500.0, 2.0, 3.0]),
                                                      (5000, [600.0, 2.0, 3.0])])
        self.assertEqual(set(b), {"smokegrenade_detonate", "inferno_startburn"})
        self.assertEqual(T.EVENTS, ["decoy_detonate", "flashbang_detonate", "hegrenade_detonate",
                                    "inferno_startburn", "smokegrenade_detonate"])


class FindTest(unittest.TestCase):
    def test_pairs_first_in_first_out(self) -> None:
        fires = pd.DataFrame([
            fire(110, "weapon_smokegrenade", team=3, place=None), fire(100, "weapon_smokegrenade"),
            fire(105, "weapon_ak47"), fire(101, "weapon_smokegrenade", OTHER),
            fire(300, "weapon_incgrenade", place=""), fire(3000, "weapon_smokegrenade"),  # 5000 is past MAX_FLIGHT
            fire(310, "weapon_decoy", team=None), fire(320, "weapon_flashbang", x=float("nan")),
        ])
        out = T.find(EVENTS, fires, ME)
        self.assertEqual([(t["tick"], t["nade"], t["land"] and t["land"][0]) for t in out],
                         [(100, "smokegrenade", 400.0), (110, "smokegrenade", 500.0), (300, "incgrenade", 700.0),
                          (310, "decoy", None), (3000, "smokegrenade", None)])
        first = out[0]
        self.assertEqual((first["side"], first["place"], first["round"]), ("T", "TSpawn", 1))
        self.assertEqual(first["from"], [10.0, 20.0, 30.0, 90.0, -10.0])
        self.assertEqual(first["vel"], [1.0, 0.0, 0.0])
        self.assertEqual(first["air_s"], round(50 / 64, 2))
        self.assertEqual((out[1]["side"], out[1]["place"]), ("CT", None))
        self.assertEqual((out[2]["place"], out[3]["side"], out[3]["air_s"]), (None, None, None))

    def test_no_fires(self) -> None:
        self.assertEqual(T.find(EVENTS, None, ME), [])
        self.assertEqual(T.find(EVENTS, pd.DataFrame(), ME), [])
        self.assertEqual(T.find({}, pd.DataFrame([{"tick": 1, "user_steamid": ME}]), ME), [])  # no positions parsed

    def test_num(self) -> None:
        self.assertIsNone(T._num(None))
        self.assertIsNone(T._num("x"))
        self.assertIsNone(T._num(float("nan")))
        self.assertEqual(T._num("1.26"), 1.3)


if __name__ == "__main__":
    unittest.main()
