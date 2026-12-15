"""coach.nadedrill, coach.dmdrill, coach.timingsdrill: spots from his throws, guns and rounds; sessions; scores."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import dmdrill as dm
from coach import nadedrill as nd
from coach import timingsdrill as td
from tests.test_xhairreplay import duel


def throw(nade="smokegrenade", land=(100.0, 0.0, 0.0), side="T", x=0.0, place="LongDoors") -> dict:
    return {"nade": nade, "side": side, "place": place, "from": [x, 0.0, 0.0, 45.0, -10.0], "vel": [1.0, 0.0, 0.0],
            "land": list(land) if land else None, "air_s": 2.0}


THROWS = [throw(), throw(land=(140.0, 0.0, 0.0), x=5.0), throw(land=(400.0, 0.0, 0.0)), throw(land=None),
          throw("decoy"), throw("incgrenade", side="CT"), throw("molotov", side="T"), throw("flashbang", side="CT")]
BOOK = {"de_dust2": [{"nade": "smokegrenade", "pos": [120.0, 0.0, 0.0]}, {"nade": "hegrenade", "pos": [9e3, 0, 0]},
                     {"nade": "decoy", "pos": [0, 0, 0]}],
        "de_nuke": [{"nade": "flashbang", "pos": [0, 0, 0]}]}


class NadeTest(unittest.TestCase):
    def test_spots(self) -> None:
        out = nd.spots([{"map": "de_dust2", "throws": THROWS}, {"throws": THROWS}, {"map": "de_inferno"}], BOOK)
        self.assertEqual(sorted(out), ["de_dust2", "de_nuke"])
        ss = out["de_dust2"]
        first = ss[0]
        self.assertEqual((first["nade"], first["count"], first["land"], first["learned"]), ("smokegrenade", 2, [120.0, 0.0, 0.0], True))
        self.assertEqual((first["pos"], first["ang"], first["label"]), ([0.0, 0.0, 0.0], [-10.0, 45.0], "T smoke from Long Doors"))
        self.assertEqual([(s["nade"], s["side"], s["weapon"]) for s in ss[1:4]],
                         [("smokegrenade", "T", "weapon_smokegrenade"), ("molotov", "CT", "weapon_incgrenade"),
                          ("molotov", "T", "weapon_molotov")])
        self.assertEqual((ss[-1]["source"], ss[-1]["pos"], ss[-1]["nade"]), ("lineups", None, "hegrenade"))
        self.assertEqual(len(ss), 6)
        with mock.patch.object(nd.gamelog, "LINEUPS", Path("/nonexistent/lineups.json")):
            self.assertEqual(list(nd.spots([{"map": "de_dust2", "throws": THROWS[:1]}])), ["de_dust2"])

    def test_files_session_cfg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(nd.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(nd.write([{"map": "de_dust2", "throws": THROWS}], out, BOOK)[0], out / "nades_de_dust2.json")
            self.assertEqual(nd.write(None, out, {}), [])
            self.assertEqual(nd.maps(["de_dust2", "de_mirage"], out), ["de_dust2"])
            s = nd.session("de_dust2", out, per_side=1)
            self.assertEqual([x["side"] for x in s["spots"]], ["T", "CT"])
            self.assertEqual((s["laps"], s["tries"], s["show_angles"]), (1, 3, False))
            self.assertEqual(len(nd.session("de_dust2", out, per_side=2)["spots"]), 4)  # topped up with practice
        self.assertIn('bind "F8" "css_nade_show"', nd.client_cfg())

    def test_score(self) -> None:
        rs = [{"t": 1, "landed": True, "first": True, "dist": 10.0}, {"t": 2, "landed": False, "first": True, "dist": 300},
              {"t": 3, "landed": True, "first": True, "shown": True}, {"t": 4, "landed": True, "first": False},
              {"t": 5, "event": "complete"}]
        g = nd.score(rs)
        self.assertEqual((g["throws"], g["tried"], g["landed_of_5"], g["landed_pct"], g["dist"], g["complete"]),
                         (4, 2, 1, 50.0, 155.0, True))
        self.assertIsNone(nd.score([], wins=[(0, 1)])["landed_of_5"])

    def test_selftest(self) -> None:
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(nd, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"n_{mp}.json"), \
                mock.patch.object(nd.setups, "load_matches", return_value=[{"map": "de_dust2", "throws": [run, *THROWS]}]), \
                mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"):
            opts = nd.test_stage(Path(tmp), 3)
            ss = json.loads((opts["folder"] / "n_de_dust2.json").read_text())
        # standing single throws first (smokes before others), then the mean of two; the running one last
        self.assertEqual([(s["nade"], s["count"]) for s in ss], [("smokegrenade", 1), ("molotov", 1), ("molotov", 1)])
        self.assertEqual((opts["tries"], opts["per_side"]), (2, 3))
        good = [{"result": "landed", "landed": True, "first": True, "land": [1, 2, 3]},
                {"result": "missed", "landed": False, "first": True, "land": [1, 2, 3]}]
        self.assertTrue(all(ok for _, ok in nd.test_checks(good)))
        self.assertFalse(any(ok for _, ok in nd.test_checks([])))


MATCH = {"map": "de_dust2", "kill_weapons": {"ak47": 3, "awp": 9, "hegrenade": 1}, "first_shot_weapons": {"glock": 5, "deagle": 1, "mp9": 1},
         "moving_first_shots_pct": 42.9, "hs_pct": 66.7}


class DmTest(unittest.TestCase):
    def test_guns_and_rule(self) -> None:
        self.assertEqual(dm.guns([MATCH]), ["weapon_glock", "weapon_ak47", "weapon_deagle"])
        self.assertEqual(dm.guns([{"lost_duels": [duel(), {}]}]), ["weapon_m4a1_silencer"])
        self.assertEqual(dm.guns([]), ["weapon_ak47"])
        self.assertEqual(dm.rule([MATCH]), ("tap", {"moving_first_shots_pct": 42.9, "hs_pct": 66.7, "gap_tap": 1.86, "gap_hs": -0.67}))
        self.assertEqual(dm.rule([{"hs_pct": 20.0}])[0], "hs")
        self.assertEqual(dm.rule([{"hs_pct": 20.0, "moving_first_shots_pct": 15.0}])[0], "hs")
        self.assertEqual(dm.rule([])[0], "tap")

    def test_files_session_cfg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dm.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(dm.write(None, out), [])
            self.assertEqual(dm.maps(["de_dust2"], out), [])
            self.assertEqual(dm.write([MATCH], out), [out / "dm.json"])
            self.assertEqual(dm.maps(["de_dust2", "de_mirage"], out), ["de_dust2", "de_mirage"])
            s = dm.session("de_mirage", out, secs=300)
        self.assertEqual((s["rule"], s["burst_max"], s["secs"], s["limits"]["weapon_ak47"]), ("tap", 5, 300, 73.1))
        self.assertIn('bind "F7" "css_dm_next"', dm.client_cfg())

    def test_score(self) -> None:
        k = {"t": 1, "rule_ok": True, "headshot": True, "moving": False}
        rs = [k, k | {"rule_ok": False, "moving": True}, {"t": 2, "rule_ok": True}, {"event": "complete", "secs": 120.0, "deaths": 3}]
        g = dm.score(rs)
        self.assertEqual((g["kills"], g["ok"], g["kills_10min"], g["hs_pct"], g["moving_pct"], g["deaths"]), (3, 2, 10.0, 66.7, 50.0, 3))
        self.assertIsNone(dm.score([k, {"event": "timeup", "secs": 30}])["kills_10min"])
        g = dm.score([], wins=[(0, 1)])
        self.assertEqual((g["hs_pct"], g["moving_pct"], g["kills_10min"]), (None, None, None))

    def test_selftest(self) -> None:
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dm, "OUT", Path(tmp) / "none"), \
                mock.patch.object(dm.setups, "load_matches", return_value=[MATCH]):
            with mock.patch.object(dm, "dm_file", side_effect=lambda folder=Path(tmp) / "none": folder / "dm.json"):
                opts = dm.test_stage(Path(tmp), 2)
            d = json.loads((opts["folder"] / "dm.json").read_text())
            self.assertEqual((d["guns"], opts["secs"]), (["weapon_ak47"], 120))
            dm.write([{"first_shot_weapons": {"glock": 1}}], Path(tmp) / "none")
            with mock.patch.object(dm, "dm_file", side_effect=lambda folder=Path(tmp) / "none": folder / "dm.json"):
                dm.test_stage(Path(tmp), 1)
            self.assertEqual(json.loads((Path(tmp) / "dm" / "dm.json").read_text())["guns"], ["weapon_ak47"])
        self.assertTrue(all(ok for _, ok in dm.test_checks([{"result": "ok", "rule_ok": True, "burst": 2, "speed": 10.0}])))
        self.assertFalse(any(ok for _, ok in dm.test_checks([])))


def rnd(n: int, side: str, mid_at: float, dist: int) -> dict:
    return {"round": n, "side": side, "spawn": [0.0, 0.0, 0.0, 90.0, 0.0],
            "places": [["TSpawn", 0.0, 0, 0.0, 0.0, 0.0], ["Mid", mid_at, dist, dist, 0.0, 0.0], ["Near", 1.0, 100, 1, 0, 0]],
            "trail": [[0.0, 0.0, 0.0, 0.0], [1.0, dist / 2, 0.0, 0.0], [9.0, 9e3, 0.0, 0.0]]}


TMATCH = {"map": "de_dust2", "death_places": {"Mid": 3, "Near": 2, "TSpawn": 1},
          "paths": [rnd(0, "T", 6.0, 1000), rnd(1, "T", 3.0, 1500), rnd(2, "CT", 8.0, 2000), {"round": 3}]}


class TimingsTest(unittest.TestCase):
    def test_routes(self) -> None:
        out = td.routes([TMATCH, {"map": "de_nuke"}, {}])
        self.assertEqual(list(out), ["de_dust2"])
        t, ct = out["de_dust2"]
        self.assertEqual((t["label"], t["round"], t["path_len"], t["par_s"], t["match_s"], t["tol_s"]),
                         ("T spawn to Mid", 0, 1000, 4.0, 3.0, 1.0))
        self.assertEqual((t["start"], t["target"]), ({"pos": [0.0, 0.0, 0.0], "ang": [0.0, 90.0]}, [1000, 0.0, 0.0]))
        self.assertEqual(t["path"], [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [2.0, 500.0, 0.0, 0.0, 0.0, 0.0], [4.0, 1000, 0.0, 0.0, 0.0, 0.0]])
        self.assertEqual(ct["side"], "CT")
        self.assertEqual(td.walk([], 1.0, [5.0, 5.0, 0.0], 2.0), [[0.0, 5.0, 5.0, 0.0, 0.0, 0.0]])

    def test_files_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(td.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(td.write([TMATCH], out), [out / "timings_de_dust2.json"])
            self.assertEqual(td.write(None, out), [])
            self.assertEqual(td.maps(["de_dust2", "de_mirage"], out), ["de_dust2"])
            s = td.session("de_dust2", out)
        self.assertEqual((s["laps"], s["per_route"], s["countdown"], len(s["routes"])), (1, 2, 3, 2))
        self.assertIn('bind "F6" "css_timing_again"', td.client_cfg())

    def test_score(self) -> None:
        rs = [{"t": 1, "route": 1, "label": "A", "ok": True, "secs": 5.0, "result": "on pace"},
              {"t": 2, "route": 1, "label": "A", "ok": True, "secs": 4.0, "result": "on pace"},
              {"t": 3, "route": 2, "ok": False, "secs": 30.0, "result": "timeout"},
              {"t": 4, "route": 2, "ok": False, "secs": 9.0, "result": "slow"}, {"event": "timeup", "t": 5}]
        g = td.score(rs)
        self.assertEqual((g["runs"], g["on_pace"], g["on_pace_pct"], g["timings_recalled"], g["best"], g["ended"]),
                         (4, 2, 50.0, 1, {"A": 4.0, "2": 9.0}, "timeup"))
        self.assertIsNone(td.score([], wins=[(0, 1)])["timings_recalled"])

    def test_selftest(self) -> None:
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(td, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"t_{mp}.json"), \
                mock.patch.object(td.setups, "load_matches", return_value=[TMATCH]):
            opts = td.test_stage(Path(tmp), 1)
            rs = json.loads((opts["folder"] / "t_de_dust2.json").read_text())
        self.assertEqual(([r["par_s"] for r in rs], opts["per_route"]), ([4.0], 1))
        self.assertTrue(all(ok for _, ok in td.test_checks([{"result": "on pace", "ok": True, "secs": 4.1}])))
        self.assertFalse(any(ok for _, ok in td.test_checks([])))


class MainTest(unittest.TestCase):
    def test_mains_print_files(self) -> None:
        for mod in (nd, dm, td):
            with mock.patch.object(mod, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
                mod.main()
            pr.assert_called_once_with(Path("/x/a.json"))


if __name__ == "__main__":
    unittest.main()
