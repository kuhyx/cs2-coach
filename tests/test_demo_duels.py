"""coach.duels: the last seconds of each lost duel from (mocked) demoparser2 tick data."""
from __future__ import annotations

import math
import unittest
from unittest import mock

import pandas as pd

from coach import duels as D

ME, KILLER, GHOST = "100", "200", "300"
NAN = float("nan")


def row(sid: int, tick: int, x: float = 1.0, weapon: object = "AK-47", health: object = 100, ammo: object = 7) -> dict:
    return {"steamid": sid, "tick": tick, "X": x, "Y": 2.04, "Z": 3.0, "yaw": 90.0, "pitch": -1.0,
            "health": health, "armor_value": 50, "has_helmet": True, "active_weapon_name": weapon, "active_weapon_ammo": ammo}


def hurt(tick: int, who: str = ME, whom: str = KILLER, weapon: str = "glock", group: str = "head", dmg: int = 74,
         hp: int = 26) -> dict:
    return {"tick": tick, "attacker_steamid": who, "user_steamid": whom, "weapon": weapon, "hitgroup": group,
            "dmg_health": dmg, "health": hp}


def fires(*shots: tuple[int, str]) -> pd.DataFrame:
    return pd.DataFrame([{"tick": t, "user_steamid": s} for t, s in shots], columns=["tick", "user_steamid"])


class HelpersTest(unittest.TestCase):
    def test_num(self) -> None:
        self.assertEqual(D._num("3"), 3.0)
        self.assertIsNone(D._num(None))
        self.assertIsNone(D._num("x"))
        self.assertIsNone(D._num(NAN))

    def test_name(self) -> None:
        self.assertEqual(D._name("AK-47"), "AK-47")
        for v in (None, NAN, "nan"):
            self.assertEqual(D._name(v), "")

    def test_loadout(self) -> None:
        self.assertEqual(D._loadout(None), {})
        r = pd.Series({"active_weapon_name": NAN, "health": NAN, "armor_value": "12", "has_helmet": False})
        self.assertEqual(D._loadout(r), {"weapon": None, "health": 0, "armor": 12, "helmet": False})

    def test_gun_skips_knives_and_gaps(self) -> None:
        rows = {(ME, 8): pd.Series({"active_weapon_name": "Knife"}), (ME, 0): pd.Series({"active_weapon_name": "Glock-18"})}
        self.assertEqual(D._gun(rows, ME, 0, 8), {"weapon": "Glock-18"})  # tick 4 has no row
        rows[(ME, 0)] = pd.Series({"active_weapon_name": "C4 Explosive"})
        self.assertEqual(D._gun(rows, ME, 0, 8), {})

    def test_ammo_of_his_last_gun(self) -> None:
        rows = {(ME, 8): pd.Series(row(1, 8, weapon=NAN, ammo=NAN)), (ME, 4): pd.Series(row(1, 4, weapon="Knife", ammo=0)),
                (ME, 0): pd.Series(row(1, 0, weapon="Glock-18", ammo=3))}
        self.assertEqual(D._ammo(rows, ME, 0, 8), 3)  # dead at 8, the knife out at 4
        rows[(ME, 0)] = pd.Series(row(1, 0, ammo=NAN))
        self.assertIsNone(D._ammo(rows, ME, 0, 8))

    def test_hits_on_the_killer_from_his_gun(self) -> None:
        self.assertEqual(D._hits(None, ME, KILLER, 0, 64), [])
        self.assertEqual(D._hits(pd.DataFrame(), ME, KILLER, 0, 64), [])
        h = pd.DataFrame([hurt(48, group="chest", dmg=20, hp=6), hurt(32), hurt(40, weapon="hegrenade"), hurt(44, weapon="inferno"),
                          hurt(36, who=KILLER, whom=ME), hurt(38, whom=GHOST), hurt(-4), hurt(70)])
        self.assertEqual(D._hits(h, ME, KILLER, 0, 64), [{"t": -0.5, "hitgroup": "head", "dmg": 74, "hp": 26},
                                                          {"t": -0.25, "hitgroup": "chest", "dmg": 20, "hp": 6}])

    def test_pose(self) -> None:
        self.assertIsNone(D._pose(None))
        self.assertIsNone(D._pose(pd.Series(row(1, 0, x=NAN))))
        self.assertEqual(D._pose(pd.Series(row(1, 0))), [1.0, 2.0, 3.0, 90.0, -1.0])


class AddTracesTest(unittest.TestCase):
    def test_nothing_to_trace(self) -> None:
        p = mock.Mock()
        duels = [{"tick": 1000, "killer": None}, {"tick": 2000}]
        D.add_traces(p, duels, ME, fires())
        p.parse_ticks.assert_not_called()
        self.assertNotIn("trace", duels[0])

    def test_no_tick_data(self) -> None:
        for ret in (None, pd.DataFrame()):
            p = mock.Mock()
            p.parse_ticks.return_value = ret
            duels = [{"tick": 1000, "killer": KILLER}]
            D.add_traces(p, duels, ME, fires())
            self.assertNotIn("trace", duels[0])

    def test_trace(self) -> None:
        span = int(D.TRACE_S * D.TICKRATE)
        df = pd.DataFrame([
            row(100, 988, x=NAN),                                    # broken pose: no frame
            row(100, 992, health=77, weapon="Glock-18"), row(100, 996, weapon="Glock-18"),
            row(100, 1000, weapon="Knife", health=0),
            row(200, 988, weapon="Knife"), row(200, 992, weapon="Knife"), row(200, 996, weapon="Knife"), row(200, 1000, weapon="Knife"),
            row(100, 1992), row(200, 1996),                          # never both at once: no frames
        ])
        p = mock.Mock()
        p.parse_ticks.return_value = df
        duels = [{"tick": 1000, "killer": KILLER}, {"tick": 2000, "killer": GHOST}, {"tick": 3000, "killer": None}]
        shots = fires((500, KILLER), (990, KILLER), (995, ME), (1000, KILLER), (1001, ME))
        D.add_traces(p, duels, ME, shots, pd.DataFrame([hurt(995)]))

        args, kw = p.parse_ticks.call_args
        self.assertEqual(args[0], D._POS + D._STATE)
        self.assertEqual(kw["players"], [100, 200, 300])
        self.assertEqual(kw["ticks"][0], 1000 - span)
        self.assertIn(2000, kw["ticks"])
        self.assertNotIn(3000, kw["ticks"])

        tr = duels[0]["trace"]
        self.assertEqual([f["t"] for f in tr["frames"]], [-0.125, -0.062, 0.0])
        self.assertEqual(tr["frames"][0]["me"], [1.0, 2.0, 3.0, 90.0, -1.0])
        self.assertEqual(tr["me"], {"weapon": "Glock-18", "health": 77, "armor": 50, "helmet": True})
        self.assertEqual(tr["killer"], {"weapon": "Knife", "health": 100, "armor": 50, "helmet": True})
        self.assertEqual(tr["killer_shots"], [round(-10 / 64, 3), 0.0])
        self.assertEqual(tr["my_shots"], [round(-5 / 64, 3)])
        self.assertEqual(tr["my_hits"], [{"t": round(-5 / 64, 3), "hitgroup": "head", "dmg": 74, "hp": 26}])
        self.assertEqual(tr["my_ammo"], 7)  # at 996, his Glock: the knife is out as he dies
        self.assertNotIn("trace", duels[1])
        self.assertNotIn("trace", duels[2])

    def test_trace_without_fires(self) -> None:
        p = mock.Mock()
        p.parse_ticks.return_value = pd.DataFrame([row(100, 1000), row(200, 1000)])
        duels = [{"tick": 1000, "killer": KILLER}]
        D.add_traces(p, duels, ME, pd.DataFrame())
        tr = duels[0]["trace"]
        self.assertEqual((tr["killer_shots"], tr["my_shots"], tr["my_hits"]), ([], [], []))
        self.assertEqual(len(tr["frames"]), 1)
        self.assertFalse(math.isnan(tr["frames"][0]["killer"][0]))


if __name__ == "__main__":
    unittest.main()
