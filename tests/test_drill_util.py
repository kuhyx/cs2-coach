"""coach.utildrill: spots from his flashes, HEs and molotovs with the enemies near; sessions; scores; self-test."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import utildrill as U


def throw(nade: str = "flashbang", side: str = "T", land=(100.0, 0.0, 0.0), enemies=1, hit: float = 0.0,
          vel=(0.0, 0.0, 0.0), place: str | None = "Mid") -> dict:
    return {"nade": nade, "side": side, "place": place, "round": 3, "tick": 100, "air_s": 1.0,
            "from": [1.0, 2.0, 3.0, 45.0, -10.0], "vel": list(vel), "land": list(land),
            "enemies": [[float(i), 0.0, 0.0, 90.0] for i in range(enemies)], "match": {"hit": hit, "team": 0.5}}


MATCHES = [
    {"map": "de_dust2", "throws": [throw(hit=1.0), throw(enemies=2), throw("incgrenade", "CT", enemies=3, hit=12.0),
                                   throw("hegrenade", land=(900.0, 0.0, 0.0)), throw(enemies=0, land=(5000.0, 0.0, 0.0)),
                                   throw("smokegrenade")]},
    {"map": "de_mirage", "throws": [throw(enemies=0)]},   # nothing near: no spots
    {"map": None, "throws": [throw()]},
    {"map": "de_inferno"},
]


class SpotsTest(unittest.TestCase):
    def test_groups_with_enemies_most_repeated_first(self) -> None:
        out = U.spots(MATCHES)
        self.assertEqual(list(out), ["de_dust2"])
        flash, he, molly = out["de_dust2"]
        self.assertEqual((flash["nade"], flash["count"], len(flash["bots"]), flash["match"]), ("flashbang", 2, 2, 0.0))
        self.assertEqual((flash["label"], flash["pos"], flash["ang"], flash["need"], flash["unit"]),
                         ("T flash from Mid", [1.0, 2.0, 3.0], [-10.0, 45.0], 2.0, "s blind"))
        self.assertEqual((he["nade"], he["count"]), ("hegrenade", 1))
        self.assertEqual((molly["nade"], molly["weapon"], molly["match"], molly["match_team"]),
                         ("molotov", "weapon_incgrenade", 12.0, 0.5))
        self.assertEqual(U.spot("de_dust2", [throw() | {"match": None}])["match"], 0.0)

    def test_write_maps_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            files = U.write(MATCHES, Path(tmp))
            self.assertEqual([f.name for f in files], ["util_de_dust2.json"])
            self.assertEqual((Path(tmp) / f"{U.CLIENT_CFG}.cfg").read_text(), U.client_cfg())
            self.assertEqual(U.maps(["de_mirage", "de_dust2"], Path(tmp)), ["de_dust2"])
            s = U.session("de_dust2", Path(tmp), per_side=1)
            self.assertEqual((s["laps"], s["tries"]), (1, 2))
            self.assertEqual([(x["side"], x["nade"]) for x in s["spots"]], [("T", "flashbang"), ("CT", "molotov")])
            with mock.patch.object(U.setups, "load_matches", return_value=[]):
                self.assertEqual(U.write(out=Path(tmp)), [])


def row(t: float, first: bool, useful: bool, nade: str = "flashbang", value: float = 1.0, match: float = 0.0) -> dict:
    return {"t": t, "first": first, "useful": useful, "nade": nade, "value": value, "match": match, "hit": value}


class ScoreTest(unittest.TestCase):
    def test_useful_pct_of_first_throws(self) -> None:
        rs = [row(10, True, True, value=3.0), row(11, False, True), row(12, True, False, "hegrenade", 10.0, 20.0),
              row(13, True, True, "molotov", 40.0), row(99, True, True), {"t": 20, "event": "complete"}]
        g = U.score(rs, wins=[(0, 50)])
        self.assertEqual((g["throws"], g["tried"], g["useful"], g["useful_pct"]), (4, 3, 2, 66.7))
        self.assertEqual((g["flash_s"], g["he_dmg"], g["molotov_dmg"], g["beat_match"]), (3.0, 10.0, 40.0, 2))
        self.assertEqual((g["complete"], g["ended"], g["ended_t"]), (True, "complete", 20))
        self.assertEqual(U.score(rs)["tried"], 4)
        empty = U.score([])
        self.assertEqual((empty["useful_pct"], empty["complete"], empty["flash_s"]), (None, False, None))


class SelfTestTest(unittest.TestCase):
    def test_stage_puts_the_replayable_spots_first(self) -> None:
        good = throw("incgrenade", "CT", land=(900.0, 0.0, 0.0), hit=30.0)
        moving = throw("incgrenade", "CT", land=(2000.0, 0.0, 0.0), hit=30.0, vel=(200.0, 0.0, 0.0))
        he = throw("hegrenade", land=(3000.0, 0.0, 0.0), hit=50.0, vel=(200.0, 0.0, 0.0))   # the only HE: staged
        matches = [{"map": U.TEST_MAP, "throws": [throw(), throw(), moving, good, he]}]
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as tmp:
            real = U.spot_file   # no data file in src: the spots come from the matches
            with mock.patch.object(U, "spot_file", lambda mp, folder=Path(src): real(mp, folder)), \
                    mock.patch.object(U.setups, "load_matches", return_value=matches):
                opts = U.test_stage(Path(tmp), 2)
            staged = json.loads(real(U.TEST_MAP, opts["folder"]).read_text())
            self.assertEqual([s["land"][0] for s in staged], [900.0, 3000.0])
            self.assertEqual(staged[0]["bots"][0][:3], staged[0]["land"])  # a bot in the molotov's fire
            self.assertEqual((opts["tries"], opts["laps"], opts["per_side"]), (2, 1, 2))

    def test_checks(self) -> None:
        good = [{"nade": "flashbang", "useful": True, "hit": 2.0, "how": "burst", "bots_placed": True},
                {"nade": "flashbang", "useful": False, "hit": 0.0, "how": "gone", "bots_placed": True},
                {"nade": "hegrenade", "useful": False, "hit": 12.0, "how": "burst", "bots_placed": True}, {"event": "complete"}]
        bad = [{"nade": "hegrenade", "useful": False, "hit": 0.0, "how": "timeout", "bots_placed": False}]
        self.assertTrue(all(ok for _, ok in U.test_checks(good)))
        self.assertFalse(any(ok for _, ok in U.test_checks(bad)))
        self.assertFalse(any(ok for _, ok in U.test_checks([])))


class MainTest(unittest.TestCase):
    def test_main_prints_the_files(self) -> None:
        out = io.StringIO()
        with mock.patch.object(U, "write", return_value=[Path("/x/util_de_dust2.json")]), redirect_stdout(out):
            U.main()
        self.assertEqual(out.getvalue(), "/x/util_de_dust2.json\n")


if __name__ == "__main__":
    unittest.main()
