"""coach.roundpaths: his spawn, places and trail each round, from one parse_ticks call."""
from __future__ import annotations

import unittest

import pandas as pd

from coach import roundpaths as R

ME, OTHER = "76561190000000001", "76561190000000011"


def frozen(*ticks: int) -> pd.DataFrame:
    return pd.DataFrame({"tick": list(ticks), "total_rounds_played": list(range(len(ticks)))})


class WindowsTest(unittest.TestCase):
    def test_to_round_end_capped_and_before_next(self) -> None:
        cap = R.CAP_S * R.TICKRATE
        w = R.windows(frozen(1000, 2000, 3000), pd.DataFrame({"tick": [500, 1500, 99999]}))
        self.assertEqual(w, [(0, 1000, 1500), (1, 2000, 2999), (2, 3000, 3000 + cap)])
        self.assertEqual(R.windows(frozen(10), None), [(0, 10, 10 + cap)])
        self.assertEqual(R.windows(None, None), [])
        self.assertEqual(R.windows(frozen(), None), [])


class Parser:
    def __init__(self, df: pd.DataFrame | None) -> None:
        self.df, self.calls = df, []

    def parse_ticks(self, fields, players=None, ticks=None):
        self.calls.append((fields, players, ticks))
        return self.df


def row(tick: int, x: float, place, alive=True, who: str = ME, team: float | None = 2) -> dict:
    return {"tick": tick, "steamid": int(who), "X": x, "Y": 0.0, "Z": 0.0, "yaw": 90.0, "pitch": 0.0,
            "last_place_name": place, "is_alive": alive, "team_num": team}


class PathsTest(unittest.TestCase):
    def test_rounds(self) -> None:
        # round 0: ticks 0..128 every 16 (9 samples), walking +100 a sample, dies at tick 128
        rs = [row(t, t / 16 * 100.0, "TSpawn" if t < 48 else "Mid") for t in range(0, 128, 16)]
        rs += [row(128, 900.0, "Mid", alive=False), row(64, 1.0, "Mid", who=OTHER)]
        rs += [row(1000, 0.0, None, alive=float("nan"))]                    # round 1: dead from the start
        rs += [row(2000, 5.0, "CTSpawn", team=None), row(2016, float("nan"), "CTSpawn")]  # round 2
        p = Parser(pd.DataFrame(rs))
        out = R.paths(p, ME, frozen(0, 1000, 2000), pd.DataFrame({"tick": [128, 1100, 2100]}))
        fields, players, ticks = p.calls[0]
        self.assertEqual((fields, players), (R.FIELDS, [int(ME)]))
        self.assertEqual(ticks[:3], [0, 16, 32])
        self.assertEqual(len(p.calls), 1)
        r0, r2 = out
        self.assertEqual((r0["round"], r0["side"], r0["spawn"]), (0, "T", [0.0, 0.0, 0.0, 90.0, 0.0]))
        self.assertEqual(r0["places"], [["TSpawn", 0.0, 0, 0.0, 0.0, 0.0], ["Mid", 0.75, 300, 300.0, 0.0, 0.0]])
        self.assertEqual([t[0] for t in r0["trail"]], [0.0, 1.0])
        self.assertEqual((r0["alive_s"], r0["died"]), (1.75, True))
        self.assertEqual((r2["round"], r2["side"], r2["died"], r2["places"][0][0]), (2, None, False, "CTSpawn"))

    def test_nothing(self) -> None:
        self.assertEqual(R.paths(Parser(None), ME, None, None), [])
        self.assertEqual(R.paths(Parser(None), ME, frozen(0), None), [])
        self.assertEqual(R.paths(Parser(pd.DataFrame()), ME, frozen(0), None), [])


if __name__ == "__main__":
    unittest.main()
