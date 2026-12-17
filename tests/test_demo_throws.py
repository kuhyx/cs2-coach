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


def util_throw(nade: str, side: str | None = "T", land=(0.0, 0.0, 0.0), air: float | None = 1.0) -> dict:
    return {"nade": nade, "side": side, "tick": 100, "air_s": air, "land": list(land) if land else None}


def snap(tick: int, who: str, team: int, x: float, alive: bool = True, yaw: float = 90.0) -> dict:
    return {"tick": tick, "steamid": who, "X": x, "Y": 0.0, "Z": 0.0, "yaw": yaw, "team_num": team, "is_alive": alive}


MATE = "76561190000000012"


class TargetsTest(unittest.TestCase):
    def test_enemies_near_the_burst_and_what_it_did(self) -> None:
        flash, he, molly = util_throw("flashbang"), util_throw("hegrenade"), util_throw("incgrenade", "CT")
        smoke, none, noside = util_throw("smokegrenade"), util_throw("flashbang", land=None), util_throw("hegrenade", None)
        out = [flash, he, molly, smoke, none, noside]
        self.assertEqual(T.util(out), [flash, he, molly])
        self.assertEqual(T.burst_tick(flash), 164)
        pos = pd.DataFrame([snap(164, OTHER, 3, 300.0), snap(164, OTHER, 3, 100.0, yaw=float("nan")),
                            snap(164, "e2", 3, 200.0), snap(164, "e3", 3, 400.0), snap(164, "e4", 3, 500.0),
                            snap(164, "e5", 3, 1400.0, alive=False), snap(164, MATE, 2, 10.0),
                            snap(164, "far", 3, 1600.0), snap(165, "late", 3, 5.0)])
        blinds = pd.DataFrame([
            {"tick": 164, "attacker_steamid": ME, "user_steamid": OTHER, "user_team_num": 3, "blind_duration": 2.5},
            {"tick": 166, "attacker_steamid": ME, "user_steamid": MATE, "user_team_num": 2, "blind_duration": 1.0},
            {"tick": 166, "attacker_steamid": ME, "user_steamid": ME, "user_team_num": 2, "blind_duration": 0.5},
            {"tick": 200, "attacker_steamid": ME, "user_steamid": OTHER, "user_team_num": 3, "blind_duration": 9.0},
            {"tick": 164, "attacker_steamid": OTHER, "user_steamid": ME, "user_team_num": 2, "blind_duration": 9.0}])
        hurts = pd.DataFrame([
            {"tick": 165, "attacker_steamid": ME, "user_steamid": OTHER, "user_team_num": 3, "dmg_health": 30, "weapon": "hegrenade"},
            {"tick": 165, "attacker_steamid": ME, "user_steamid": OTHER, "user_team_num": 3, "dmg_health": 20, "weapon": "ak47"},
            {"tick": 300, "attacker_steamid": ME, "user_steamid": MATE, "user_team_num": 2, "dmg_health": 8, "weapon": "inferno"},
            {"tick": 400, "attacker_steamid": ME, "user_steamid": ME, "user_team_num": 3, "dmg_health": 4, "weapon": "inferno"}])
        T.targets(out, pos, blinds, hurts, ME)
        # nearest BOTS: the one with no yaw, the dead, the far one and the next tick's are left out
        self.assertEqual(flash["enemies"], [[200.0, 0.0, 0.0, 90.0], [300.0, 0.0, 0.0, 90.0], [400.0, 0.0, 0.0, 90.0]])
        self.assertEqual(flash["match"], {"hit": 2.5, "team": 1.5})
        self.assertEqual(he["enemies"], [[200.0, 0.0, 0.0, 90.0], [300.0, 0.0, 0.0, 90.0], [400.0, 0.0, 0.0, 90.0]])
        self.assertEqual(he["match"], {"hit": 30.0, "team": 0.0})
        self.assertEqual(molly["enemies"], [[10.0, 0.0, 0.0, 90.0]])   # a CT's enemies are the Ts
        self.assertEqual(molly["match"], {"hit": 8.0, "team": 4.0})
        self.assertNotIn("enemies", smoke)

    def test_no_positions_or_events(self) -> None:
        out = [util_throw("flashbang")]
        T.targets(out, None, None, pd.DataFrame(), ME)
        self.assertEqual((out[0]["enemies"], out[0]["match"]), ([], {"hit": 0.0, "team": 0.0}))


if __name__ == "__main__":
    unittest.main()
