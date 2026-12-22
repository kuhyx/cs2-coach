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


def pos(t: int, mate_alive: bool = True, inv: object = None, spotted: object = None, gear: object = None,
        hand: object = None) -> list[dict]:
    return [{"tick": t - 1, "steamid": ME, "X": 0.0, "Y": 0.0, "team_num": 3, "is_alive": True,
             "inventory": inv, "approximate_spotted_by": spotted, "current_equip_value": gear, "active_weapon_name": hand},
            {"tick": t - 1, "steamid": MATE, "X": 300.0, "Y": 400.0, "team_num": 3, "is_alive": mate_alive,
             "inventory": None, "approximate_spotted_by": None},
            {"tick": t - 1, "steamid": FOE, "X": 9.0, "Y": 9.0, "team_num": 2, "is_alive": True,
             "inventory": None, "approximate_spotted_by": None}]


class ContextTest(unittest.TestCase):
    def test_context(self) -> None:
        p = pd.DataFrame(pos(100, inv=["AK-47", "Flashbang", "Decoy Grenade", "Molotov"], spotted=[FOE, "8"], gear=4300.0,
                             hand="High Explosive Grenade") + pos(200, mate_alive=False, inv=float("nan"), hand=float("nan")) + pos(300))
        ends = pd.DataFrame({"round": [1, 2], "winner": ["CT", "T"]})
        got = C.context(p, deaths((100, 3, 0), (200, 3, 1), (300, 2, 5), (400, 3, 0)), ME, ends)
        self.assertEqual(got[100], {"mate_dist": 500, "nades": ["flashbang", "molotov"], "seen_by": 2, "won": True,
                                    "equip": 4300, "in_hand": "High Explosive Grenade", "mates_alive": 1, "foes_alive": 1})
        self.assertEqual(got[200], {"mate_dist": None, "nades": [], "seen_by": 0, "won": False,
                                    "equip": None, "in_hand": None, "mates_alive": 0, "foes_alive": 1})
        self.assertEqual(got[300]["won"], None)  # no round_end for round 6
        self.assertEqual(got[400], {"mate_dist": None, "nades": [], "seen_by": 0, "won": True,
                                    "equip": None, "in_hand": None, "mates_alive": 0, "foes_alive": 0})  # no frame at all

    def test_winners(self) -> None:
        self.assertEqual(C.winners(pd.DataFrame({"tick": [1]})), {})
        self.assertEqual(C.winners(pd.DataFrame({"round": [3], "winner": ["T"]})), {3: "T"})


class Sight:
    """demoparser2's parse_ticks of SIGHT_FIELDS: `spots` {tick: {steamid: (team, alive, spotted_by)}}."""
    def __init__(self, spots: dict | None, empty: bool = False) -> None:
        self.spots, self.empty, self.asked = spots, empty, []

    def parse_ticks(self, fields, ticks=None):  # noqa: ANN001
        self.asked.append((fields, ticks))
        if self.spots is None:
            return None
        if self.empty:
            return pd.DataFrame()
        return pd.DataFrame([{"tick": t, "steamid": float(s), "team_num": tm, "is_alive": a, "approximate_spotted_by": by}
                             for t, row in self.spots.items() if t in ticks for s, (tm, a, by) in row.items()])


def mine(*rows: tuple) -> pd.DataFrame:
    return pd.DataFrame([{"tick": t, "attacker_steamid": att, "user_team_num": 3} for t, att in rows])


class SightTest(unittest.TestCase):
    def test_when_a_mate_first_saw_his_killer(self) -> None:
        spots = {
            1032: {FOE: (2, True, [int(ME), 8]), MATE: (3, True, None)},  # only he and a stranger saw him
            1056: {FOE: (2, True, [int(MATE)]), MATE: (3, True, None)},   # 0.88 s after the death
            2000: {FOE: (2, True, float("nan")), MATE: (3, True, None)},  # nobody saw him at all
            3000: {"5": (2, True, [int(MATE)]), MATE: (3, True, None)},   # a foe, but not his killer
        }
        p = Sight(spots)
        got = C.sight(p, mine((1000, FOE), (2000, FOE), (3000, FOE), (4000, None), (5000, ME)), ME)
        self.assertEqual(got, {1000: 0.88, 2000: None, 3000: None})
        fields, ticks = p.asked[0]
        self.assertEqual((fields, ticks[0], ticks[-1]), (C.SIGHT_FIELDS, 1000 - 64, 3000 + 192))
        dead = {960: {FOE: (2, True, [int(MATE)]), MATE: (3, False, None)}}
        self.assertEqual(C.sight(Sight(dead), mine((1000, FOE)), ME), {1000: None})  # a dead mate's sight

    def test_no_frame(self) -> None:
        self.assertEqual(C.sight(Sight({}), mine((10, None)), ME), {})  # no enemy's kill: nothing asked
        self.assertEqual(C.sight(Sight(None), mine((1000, FOE)), ME), {})
        self.assertEqual(C.sight(Sight({}, empty=True), mine((1000, FOE)), ME), {})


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
        self.assertEqual(f, {"mine": -0.5, "his": -0.75, "gap": 0.25, "aim_at": "his", "speed": 160, "limit": 73, "off": 0.0,
                             "miss": f["miss"], "gun": "AK-47", "his_gun": "M4A4", "hp": 80, "shots": [-0.5], "hits": None, "ammo": None})
        self.assertEqual(f["miss"]["u"], 0.0)
        f = D.facts(trace([], [], gun=""))
        self.assertEqual((f["gap"], f["speed"], f["off"], f["miss"], f["limit"]), (None, None, None, None, 78))
        self.assertEqual(D.speed([{"t": 0, "me": [0, 0]}], 0), 0.0)


if __name__ == "__main__":
    unittest.main()
