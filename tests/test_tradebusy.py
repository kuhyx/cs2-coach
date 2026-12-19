"""coach.tradebusy: a closer enemy in sight, or the killer on another level (round review 1797709033588)."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import deathkinds, tradeband, tradedrill
from coach import tradebusy as B

ME, KILLER, NEAR, FAR, MATE, DEAD = "1", "9", "7", "8", "2", "6"
T = 1000


class Parser:
    """`rows`: {"tick", "steamid", X, Y, team_num, is_alive, approximate_spotted_by}."""
    def __init__(self, rows: list[dict]) -> None:
        self.rows, self.asked = rows, []

    def parse_ticks(self, props, players, ticks):
        self.asked.append((props, players))
        return pd.DataFrame([r for r in self.rows if r["tick"] in ticks])


def row(tick: int, who: str, x: float, team: int = 2, alive: bool = True, by: object = None) -> dict:
    return {"tick": tick, "steamid": int(who), "X": x, "Y": 0.0, "team_num": team, "is_alive": alive,
            "approximate_spotted_by": by}


def chance(tick: int = T, killer_dist: int = 800, kz: float = 118.0) -> dict:
    return {"tick": tick, "me": {"pos": [0.0, 0.0, 1.0]}, "killer": {"pos": [killer_dist, 0.0, kz]},
            "killer_dist": killer_dist, "seen_s": 0.0, "outcome": "missed"}


class MarkTest(unittest.TestCase):
    def test_closer_enemies_in_sight_and_the_height(self) -> None:
        rows = [row(T - 1, ME, 0.0, team=3, by=[]), row(T - 1, KILLER, 800.0, by=[int(ME)]),
                row(T - 1, NEAR, 130.0, by=float("nan")), row(T - 1, FAR, 340.0),     # nearer; seen later, earlier
                row(T - 1, "5", 1200.0, by=[int(ME)]),                                # farther than the killer
                row(T - 1, DEAD, 50.0, alive=False, by=[int(ME)]), row(T - 1, MATE, 40.0, team=3, by=[int(ME)]),
                row(T - 1, "4", 60.0, team=1, by=[int(ME)]),                          # a spectator
                row(T - 1, "3", 200.0),                                               # nearer, never in sight
                row(T + 48, NEAR, 130.0, by=[int(ME)]),                               # he is in its sight 0.75 s on
                row(T - 64, ME, 0.0, team=3, by=[int(FAR)]),                          # he had it spotted 1 s before
                row(T + 68, "3", 200.0, by=[int(ME)])]                                # past BUSY_S
        p = Parser(rows)
        got = B.mark(p, [chance(), chance(T + 5000)], {T: KILLER, T + 5000: KILLER}, ME)
        self.assertEqual([(c["busy"], c["killer_dz"]) for c in got], [(2, 117), (0, 117)])  # the 2nd: no row of him
        self.assertEqual(p.asked, [(["X", "Y", "team_num", "is_alive", "approximate_spotted_by"], None)])

    def test_no_chance_or_no_sight_column(self) -> None:
        p = Parser([])
        self.assertEqual(B.mark(p, [], {}, ME), [])
        self.assertEqual(p.asked, [])
        self.assertEqual(B.mark(Parser([]), [chance(kz=-100.0)], {T: KILLER}, ME), [chance(kz=-100.0) | {"busy": 0, "killer_dz": -101}])
        none = type("P", (), {"parse_ticks": lambda *a, **k: None})()
        self.assertEqual(B.mark(none, [chance()], {}, ME)[0]["busy"], 0)


class RulesTest(unittest.TestCase):
    def test_not_trade_and_level(self) -> None:
        self.assertEqual([B.not_trade({"busy": b, "killer_dist": d}) for b, d in ((1, 601), (1, 600), (0, 900), (2, 796))],
                         [True, False, False, True])
        self.assertFalse(B.not_trade({}))
        self.assertFalse(B.not_trade({"busy": True, "killer_dist": 900}))  # a bool is no count
        self.assertEqual([B.level({"killer_dz": z, "killer_dist": d}) for z, d in ((97, 701), (-97, 701), (96, 900), (120, 700))],
                         [True, True, False, False])
        self.assertFalse(B.level({"killer_dist": 900}))

    def test_drill_leaves_out_unseen_and_busy(self) -> None:
        self.assertEqual([B.drill(c) for c in ({"seen_s": 0.0}, {"seen_s": None}, {"seen_s": 1.0, "busy": 1, "killer_dist": 796},
                                               {"seen_s": 1.0, "busy": 1, "killer_dist": 500})], [True, False, False, True])

    def test_the_drill_spots(self) -> None:
        base = {"round": 0, "place": "UnderA", "me": {"weapon": "USP-S", "pos": [0, 0, 0], "ang": [0, 0]},
                "mate": {"pos": [1, 0, 0], "ang": [0, 0]}, "killer": {"weapon": "usp_silencer", "pos": [796, 0, 117], "ang": [0, 0]}}
        cs = [base | {"tick": 1, "outcome": "missed", "seen_s": 0.0, "dist": 38, "killer_dist": 796, "busy": 2, "killer_dz": 117},
              base | {"tick": 2, "outcome": "missed", "seen_s": 0.0, "dist": 38, "killer_dist": 796, "busy": 0, "killer_dz": 117},
              base | {"tick": 3, "outcome": "missed", "seen_s": 0.0, "dist": 38, "killer_dist": 650, "busy": 0, "killer_dz": 0}]
        ss = tradedrill.spots([{"map": "de_dust2", "trade_chances": cs}])["de_dust2"]
        self.assertEqual([(s["killer_dist"], s["killer_dz"]) for s in ss], [(796, 117), (650, 0)])
        self.assertEqual([(s["killer_dist"], s["band"]) for s in tradeband.banded(ss)], [(650, 0), (796, 2)])


class FlagTest(unittest.TestCase):
    def test_a_busy_chance_is_no_missed_trade(self) -> None:
        c = {"tick": 50, "round": 0, "place": "UnderA", "killer": {"weapon": "usp_silencer"}, "outcome": "missed",
             "seen_s": 0.0, "dist": 38, "killer_dist": 796, "busy": 2}
        m = deathkinds.trade(c)
        self.assertEqual((m["reasons"], m["score"], m["busy"]), (
            {"other": "other enemy closer: not a trade: 2 enemies nearer you than his killer (796 u)"}, {}, 2))
        self.assertEqual(list(deathkinds.trade(c | {"killer_dist": 500})["reasons"]), ["trade"])
        self.assertTrue(deathkinds.trade(c | {"busy": 1})["reasons"]["other"].endswith(": 1 enemy nearer you than his killer (796 u)"))
