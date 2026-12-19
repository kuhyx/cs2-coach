"""coach.replay: the all-player 2D replay of a match, from a fake demoparser2."""
from __future__ import annotations

import gzip
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from coach import replay as R

ME, FOE = "76561198009649542", "76561199000000001"
# round 1 live from tick 1000 to 1064 (1 s), round 2 from 2000 to 2032
FREEZE = pd.DataFrame({"tick": [1000, 2000], "total_rounds_played": [0, 1], "is_warmup_period": [False, False]})
ENDS = pd.DataFrame({"tick": [1064, 2032], "winner": [2, "CT"], "total_rounds_played": [1, 2],
                     "is_warmup_period": [False, False]})


def tick(t: int, sid: str, team: int, alive: bool = True, x: float = 10.4, **o: object) -> dict:
    return {"tick": t, "steamid": sid, "name": "kuhy" if sid == ME else "foe", "X": x, "Y": 20.6, "Z": -3.0,
            "yaw": 91.7, "health": 100, "is_alive": alive, "team_num": team} | o


TICKS = pd.DataFrame([tick(1000, ME, 2), tick(1000, FOE, 3), tick(1016, ME, 2, alive=False),
                      tick(1016, FOE, 3, x=float("nan")), tick(1016, "0", 2), tick(1032, "", 3),
                      tick(2000, ME, 3), tick(2000, FOE, 0)])
DEATHS = pd.DataFrame([
    {"tick": 1010, "attacker_steamid": FOE, "user_steamid": ME, "weapon": "ak47", "headshot": True,
     "attacker_X": 1.0, "attacker_Y": 2.0, "user_X": 3.0, "user_Y": 4.0, "is_warmup_period": False},
    {"tick": 1005, "attacker_steamid": None, "user_steamid": FOE, "weapon": "world", "headshot": False,
     "attacker_X": None, "attacker_Y": None, "user_X": 5.0, "user_Y": 6.0, "is_warmup_period": False},
    {"tick": 1011, "attacker_steamid": FOE, "user_steamid": ME, "weapon": "ak47", "headshot": False,
     "attacker_X": 1.0, "attacker_Y": 2.0, "user_X": None, "user_Y": 4.0, "is_warmup_period": False},
    {"tick": 1500, "attacker_steamid": FOE, "user_steamid": ME, "weapon": "ak47", "headshot": False,
     "attacker_X": 1.0, "attacker_Y": 2.0, "user_X": 3.0, "user_Y": 4.0, "is_warmup_period": False},
    {"tick": 10, "attacker_steamid": FOE, "user_steamid": ME, "weapon": "ak47", "headshot": False,
     "attacker_X": 1.0, "attacker_Y": 2.0, "user_X": 3.0, "user_Y": 4.0, "is_warmup_period": True},
])
SMOKES = pd.DataFrame([{"tick": 1032, "user_steamid": f"{ME}.0", "x": 1.0, "y": 2.0, "z": 3.0},
                       {"tick": 1033, "user_steamid": ME, "x": None, "y": 2.0, "z": 3.0}])
PLANT = pd.DataFrame([{"tick": 2010, "user_X": 7.0, "user_Y": 8.0}, {"tick": 2011, "user_X": None, "user_Y": 8.0},
                      {"tick": 9999, "user_X": 7.0, "user_Y": 8.0}])


class FakeParser:
    def __init__(self, ticks: pd.DataFrame | None = TICKS) -> None:
        self.ticks = ticks

    def parse_events(self, names: list[str], other: list[str]) -> list[tuple[str, pd.DataFrame]]:
        have = {"round_freeze_end": FREEZE, "round_end": ENDS, "smokegrenade_detonate": SMOKES}
        return [(n, have[n]) for n in names if n in have]

    def parse_event(self, name: str, player: list[str], other: list[str]) -> pd.DataFrame | None:
        if name == "bomb_exploded":
            raise Exception("EventNotFound")  # noqa: TRY002 - what demoparser2 raises
        return {"player_death": DEATHS, "bomb_planted": PLANT}.get(name, pd.DataFrame())

    def parse_ticks(self, fields: list[str], ticks: list[int]) -> pd.DataFrame | None:
        return self.ticks


class Build(unittest.TestCase):
    def test_from_parser(self) -> None:
        r = R.from_parser(FakeParser(), ME, "de_dust2")
        self.assertEqual((r["v"], r["map"], r["step_s"]), (2, "de_dust2", 0.25))
        self.assertEqual(sorted(r["players"]), [ME, FOE])
        one, two = r["rounds"]
        self.assertEqual((one["round"], one["side"], one["winner"], one["len_s"]), (0, "T", "T", 1.0))
        self.assertEqual((one["tick0"], two["tick0"]), (1000, 2000))
        self.assertEqual((two["side"], two["winner"], two["teams"]), ("CT", "CT", {ME: "CT"}))
        self.assertEqual(one["pos"][ME][:2], [[10, 21, -3, 92, 100], None])
        self.assertEqual(one["pos"][FOE][1], None)  # NaN position
        self.assertEqual(len(one["pos"][ME]), 5)
        self.assertEqual([k["t"] for k in one["kills"]], [0.08, 0.16])
        self.assertIsNone(one["kills"][0]["k"])
        self.assertEqual(one["kills"][1] | {}, {"t": 0.16, "killer": FOE, "victim": ME, "weapon": "ak47",
                                                "hs": True, "k": [1, 2], "v": [3, 4]})
        self.assertEqual(one["nades"], [{"t": 0.5, "kind": "smoke", "by": ME, "at": [1, 2, 3]}])
        self.assertEqual(two["bomb"], [{"t": 0.16, "what": "planted", "at": [7, 8]},
                                       {"t": 0.17, "what": "planted", "at": None}])

    def test_no_rounds(self) -> None:
        p = FakeParser()
        p.parse_events = lambda names, other: []  # type: ignore[method-assign]
        self.assertEqual(R.from_parser(p, ME, "de_x")["rounds"], [])

    def test_empty_ticks(self) -> None:
        r = R.from_parser(FakeParser(None), ME, "de_x")
        self.assertEqual([x["pos"] for x in r["rounds"]], [{}, {}])

    def test_helpers(self) -> None:
        self.assertIsNone(R._f("x"))
        self.assertIsNone(R._i(float("nan")))
        self.assertEqual([R._sid(v) for v in (None, "nan", "12.0", 34)], ["", "", "12", "34"])
        self.assertEqual(R._winners(None), {})
        self.assertEqual(R._winners(pd.DataFrame([{"tick": 1, "winner": "x"}])), {1: None})


class Files(unittest.TestCase):
    def setUp(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        for name, val in (("REPLAYS", tmp / "replays"), ("DEMOS", tmp / "demos")):
            p = mock.patch.object(R, name, val)
            p.start()
            self.addCleanup(p.stop)
        (tmp / "demos").mkdir()
        (tmp / "demos" / "m.dem").write_bytes(b"demo")
        fake = types.ModuleType("demoparser2")
        fake.DemoParser = lambda path: FakeParser()  # type: ignore[attr-defined]
        m = mock.patch.dict(sys.modules, {"demoparser2": fake})
        m.start()
        self.addCleanup(m.stop)

    def test_path(self) -> None:
        self.assertIsNone(R.path("../x"))
        self.assertEqual(R.path("abc").name, "abc.v2.json.gz")

    def test_build_and_load(self) -> None:
        match = {"demo": "m.dem", "player": ME, "map": "de_dust2"}
        self.assertIsNone(R.build("m", {"demo": ""}))
        self.assertIsNone(R.build("m", {"demo": "gone.dem"}))
        self.assertIsNone(R.load("../m", match))
        self.assertIsNone(R.load("m", None))
        self.assertIsNone(R.load("m", {"demo": "gone.dem"}))
        body = R.load("m", match)
        self.assertEqual(json.loads(gzip.decompress(body))["map"], "de_dust2")
        self.assertEqual(R.load("m", None), body)  # cached on disk


if __name__ == "__main__":
    unittest.main()
