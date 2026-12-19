"""coach.deathctx and coach.duelmath: what stood around a death, and a lost duel's numbers."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import deathctx as C
from coach import duelmath as D

ME, MATE, FOE = "1", "2", "9"


def deaths(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame([{"tick": t, "user_team_num": team, "user_X": 0.0, "user_Y": 0.0, "total_rounds_played": r}
                         for t, team, r in rows])


def pos(t: int, mate_alive: bool = True, inv: object = None, spotted: object = None, gear: object = None) -> list[dict]:
    return [{"tick": t - 1, "steamid": ME, "X": 0.0, "Y": 0.0, "team_num": 3, "is_alive": True,
             "inventory": inv, "approximate_spotted_by": spotted, "current_equip_value": gear},
            {"tick": t - 1, "steamid": MATE, "X": 300.0, "Y": 400.0, "team_num": 3, "is_alive": mate_alive,
             "inventory": None, "approximate_spotted_by": None},
            {"tick": t - 1, "steamid": FOE, "X": 9.0, "Y": 9.0, "team_num": 2, "is_alive": True,
             "inventory": None, "approximate_spotted_by": None}]


class ContextTest(unittest.TestCase):
    def test_context(self) -> None:
        p = pd.DataFrame(pos(100, inv=["AK-47", "Flashbang", "Decoy Grenade", "Molotov"], spotted=[FOE, "8"], gear=4300.0)
                         + pos(200, mate_alive=False, inv=float("nan")) + pos(300))
        ends = pd.DataFrame({"round": [1, 2], "winner": ["CT", "T"]})
        got = C.context(p, deaths((100, 3, 0), (200, 3, 1), (300, 2, 5), (400, 3, 0)), ME, ends)
        self.assertEqual(got[100], {"mate_dist": 500, "nades": ["flashbang", "molotov"], "seen_by": 2, "won": True,
                                    "equip": 4300, "mates_alive": 1, "foes_alive": 1})
        self.assertEqual(got[200], {"mate_dist": None, "nades": [], "seen_by": 0, "won": False,
                                    "equip": None, "mates_alive": 0, "foes_alive": 1})
        self.assertEqual(got[300]["won"], None)  # no round_end for round 6
        self.assertEqual(got[400], {"mate_dist": None, "nades": [], "seen_by": 0, "won": True,
                                    "equip": None, "mates_alive": 0, "foes_alive": 0})  # no frame at all

    def test_winners(self) -> None:
        self.assertEqual(C.winners(pd.DataFrame({"tick": [1]})), {})
        self.assertEqual(C.winners(pd.DataFrame({"round": [3], "winner": ["T"]})), {3: "T"})


def trace(mine: list[float], his: list[float], step: float = 0.0, gun: str = "AK-47") -> dict:
    frames = [{"t": round(-1 + i / 16, 4), "me": [i * step, 0, 0, 0, 0], "killer": [1000, 0, 0, 180, 0]}
              for i in range(17)]
    return {"me": {"weapon": gun, "health": 80}, "killer": {"weapon": "M4A4"}, "frames": frames,
            "my_shots": mine, "killer_shots": his}


class DuelMathTest(unittest.TestCase):
    def test_limit_and_burst(self) -> None:
        self.assertAlmostEqual(D.limit("AK-47"), 215 * 0.34)
        self.assertAlmostEqual(D.limit(None), 230 * 0.34)
        self.assertIsNone(D.burst([]))
        self.assertEqual(D.burst([-2.0, -0.6, -0.4, -0.2]), -0.6)  # the last burst's first shot
        self.assertEqual(D.burst([-0.3]), -0.3)

    def test_facts(self) -> None:
        self.assertIsNone(D.facts(None))
        self.assertIsNone(D.facts({"frames": []}))
        f = D.facts(trace([-0.5], [-0.75], step=10))
        self.assertEqual(f, {"mine": -0.5, "his": -0.75, "gap": 0.25, "speed": 160, "limit": 73, "off": 0.0,
                             "gun": "AK-47", "his_gun": "M4A4", "hp": 80})
        f = D.facts(trace([], [], gun=""))
        self.assertEqual((f["gap"], f["speed"], f["off"], f["limit"]), (None, None, None, 78))
        self.assertEqual(D.speed([{"t": 0, "me": [0, 0]}], 0), 0.0)


if __name__ == "__main__":
    unittest.main()
