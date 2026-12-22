"""coach.trades: trade chances from a match's deaths and his position a tick before."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import trades as T

ME, MATE, MATE2, KILLER = "1", "2", "3", "9"


def death(tick: int, user: str, att: str | None, weapon: str = "ak47", ut: int = 3, at: int = 2, x: float = 100.0) -> dict:
    return {"tick": tick, "user_steamid": user, "attacker_steamid": att, "weapon": weapon, "user_team_num": ut,
            "attacker_team_num": at, "total_rounds_played": 4, "user_last_place_name": "LongDoors",
            **{f"{w}_{k}": v for w in ("user", "attacker") for k, v in
               (("X", x), ("Y", 0.0), ("Z", 1.0), ("yaw", 90.0), ("pitch", 2.0))}}


class Parser:
    """`rows`: his poses; `spots`: {"tick", "steamid", "approximate_spotted_by"} (the sight)."""
    def __init__(self, rows: list[dict], spots: list[dict] | None = None) -> None:
        self.rows, self.spots = rows, spots or []

    def parse_ticks(self, props, players, ticks):  # noqa: ANN001
        rows = self.spots if props == ["approximate_spotted_by"] else self.rows
        return pd.DataFrame([r for r in rows if r["tick"] in ticks])


def spot(tick: int, who: str, by: object) -> dict:
    return {"tick": tick, "steamid": int(who), "approximate_spotted_by": by}


def me(tick: int, alive: bool = True, team: int = 3, x: float = 0.0) -> dict:
    return {"tick": tick, "X": x, "Y": 0.0, "Z": 1.0, "yaw": 10.0, "pitch": 0.5, "team_num": team,
            "is_alive": alive, "active_weapon_name": "AK-47", "active_weapon_ammo": 0}


class ChancesTest(unittest.TestCase):
    def test_a_mate_down_near_him_with_what_came_of_it(self) -> None:
        deaths = pd.DataFrame([
            death(100, MATE, KILLER), death(150, KILLER, ME, ut=2, at=3),            # he traded
            death(400, MATE2, KILLER), death(420, ME, KILLER, ut=3, at=2),           # he died too
            death(700, MATE, KILLER), death(720, KILLER, MATE2, ut=2, at=3),         # a mate traded
            death(1000, MATE, KILLER),                                              # missed
            death(1300, MATE, KILLER, x=5000.0),                                    # too far
            death(1600, MATE, KILLER, weapon="hegrenade"),                          # not a gun
            death(1900, MATE, KILLER), death(2200, MATE, KILLER),                    # he dead / other team
            death(2500, MATE, KILLER), death(2800, MATE, KILLER, x=float("nan")),    # no row / NaN
            death(3100, MATE, KILLER),
        ])
        rows = [me(99), me(399), me(699), me(999), me(1299), me(1599), me(1899, alive=False), me(2199, team=2),
                me(2799), {**me(3099), "X": None}]
        spots = [spot(180, KILLER, [int(ME)]),           # he saw him just after the trade: the flag's lag
                 spot(400, ME, [int(KILLER)]),           # the killer saw him
                 spot(700, KILLER, float("nan")), spot(704, KILLER, []),  # nobody saw anybody
                 spot(1356, KILLER, [int(ME)])]          # past the window (TRADE_S and the lag)
        got = T.chances(Parser(rows, spots), deaths, ME)
        self.assertEqual([c["outcome"] for c in got], ["traded", "died", "mate_traded", "missed"])
        self.assertEqual([c["seen_s"] for c in got], [1.25, 0.0, None, None])
        c = got[0]
        self.assertEqual((c["round"], c["tick"], c["place"], c["dist"], c["killer_dist"]), (4, 100, "LongDoors", 100, 100))
        self.assertEqual(c["me"], {"weapon": "AK-47", "ammo": 0, "pos": [0.0, 0.0, 1.0], "ang": [0.5, 10.0]})
        self.assertEqual(c["killer"], {"weapon": "ak47", "pos": [100.0, 0.0, 1.0], "ang": [2.0, 90.0]})
        self.assertEqual(c["mate"], {"pos": [100.0, 0.0, 1.0], "ang": [2.0, 90.0]})
        self.assertFalse(c["headshot"])
        self.assertEqual((c["busy"], c["killer_dz"]), (0, 0))  # no enemy rows: none nearer (coach.tradebusy)

    def test_ammo(self) -> None:  # his magazine as the mate died (coach.duelhits); None: not read
        self.assertEqual([T._ammo(v) for v in (12.0, float("nan"), None, "x")], [12, None, None, None])

    def test_the_kills_headshot(self) -> None:
        deaths = pd.DataFrame([death(100, MATE, KILLER) | {"headshot": True}])
        self.assertTrue(T.chances(Parser([me(99)]), deaths, ME)[0]["headshot"])  # no sight rows: seen_s None

    def test_nothing_to_find(self) -> None:
        self.assertEqual(T.chances(Parser([]), pd.DataFrame(), ME), [])
        self.assertEqual(T.chances(Parser([]), pd.DataFrame([death(5, ME, KILLER)]), ME), [])
        self.assertEqual(T.chances(Parser([]), pd.DataFrame([death(5, MATE, KILLER)]), ME), [])
