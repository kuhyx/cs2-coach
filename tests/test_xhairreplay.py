"""coach.xhairreplay: crosshair spots from lost duels, the session part, and the plugin's rows scored."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import xhairreplay as xr


def frames(n: int = 41) -> list[dict]:
    """4 s at 10 Hz. Me walking +x at the origin's side, looking +x; killer 1000 units up +y."""
    return [{"t": round(-4.0 + i * 0.1, 3), "me": [float(i), 0.0, 0.0, 0.0, 0.0],
             "killer": [0.0, 1000.0, 0.0, -90.0, 0.0]} for i in range(n)]


def duel(place: str = "LongA", traced: bool = True, shots: list[float] | None = None) -> dict:
    d = {"round": 3, "weapon": "ak47", "me": {"place": place}, "enemy": {"place": "LongDoors"}}
    if traced:
        d["trace"] = {"me": {"weapon": "M4A1-S", "health": 80, "armor": 100, "helmet": True},
                      "killer": {"weapon": "AK-47", "health": 100, "armor": 100, "helmet": True},
                      "frames": frames(), "killer_shots": [-1.0, 0.0] if shots is None else shots}
    return d


class AngleTest(unittest.TestCase):
    def test_aim_level_and_up(self) -> None:
        self.assertEqual(xr.aim([0, 0, 0], [100, 0, 0]), (0.0, 0.0))
        yaw, pitch = xr.aim([0, 0, 0], [0, 100, 100])
        self.assertAlmostEqual(yaw, 90.0)
        self.assertAlmostEqual(pitch, -45.0)  # looking up is negative pitch

    def test_wrap(self) -> None:
        self.assertEqual(xr.wrap(190.0), -170.0)
        self.assertEqual(xr.wrap(-190.0), 170.0)
        self.assertEqual(xr.wrap(180.0), -180.0)

    def test_off_deg(self) -> None:
        self.assertEqual(xr.off_deg([0, 0, 0, 0.0, 0.0], [100, 0, 0]), 0.0)
        self.assertEqual(xr.off_deg([0, 0, 0, 0.0, 0.0], [0, 100, 0]), 90.0)
        self.assertEqual(xr.off_deg([0, 0, 0, 350.0, 0.0], [100, 0, 0]), 10.0)  # across the wrap
        self.assertEqual(xr.off_deg([0, 0, 0, 3.0, 4.0], [100, 0, 0]), 5.0)     # yaw and pitch combined


class SpotTest(unittest.TestCase):
    def test_spot_from_contact(self) -> None:
        s = xr.spot(duel(), "de_dust2")
        assert s is not None
        self.assertEqual(s["label"], "Long A vs Long Doors")
        self.assertEqual(s["me"]["weapon"], "weapon_m4a1_silencer")
        self.assertEqual(s["me"]["health"], 80)
        self.assertEqual(s["me"]["pos"], [15.0, 0.0, 0.0])         # frame at -2.5 s = contact (-1.0) - LEAD_S
        self.assertEqual(s["me"]["ang"], [0.0, 0.0])
        self.assertEqual(s["killer"]["weapon"], "weapon_ak47")
        self.assertEqual(s["killer"]["pos"], [0.0, 1000.0, 0.0])
        self.assertEqual(s["killer"]["ang"], [0.0, -90.0])
        self.assertEqual(len(s["me_frames"]), 16)                  # -2.5 .. -1.0 at 10 Hz
        self.assertEqual(s["me_frames"][0][:2], [0.0, 15.0])         # times from the start
        self.assertAlmostEqual(s["match_deg"], 91.7, places=1)      # looking +x, he was up +y and a bit behind
        self.assertIn("react_s", s)

    def test_no_shots_contact_is_death_and_start_clamped(self) -> None:
        s = xr.spot(duel(shots=[]), "de_dust2")
        assert s is not None
        self.assertEqual(s["me"]["pos"], [25.0, 0.0, 0.0])          # 0.0 - 1.5 s
        d = duel(shots=[-3.9])
        s = xr.spot(d, "de_dust2")
        assert s is not None
        self.assertEqual(s["me"]["pos"], [0.0, 0.0, 0.0])           # clamped to the first frame

    def test_untraced_or_short_is_none(self) -> None:
        self.assertIsNone(xr.spot(duel(traced=False), "de_dust2"))
        d = duel()
        d["trace"]["frames"] = d["trace"]["frames"][:1]
        self.assertIsNone(xr.spot(d, "de_dust2"))

    def test_spots_by_map_worst_first(self) -> None:
        aimed = duel("Mid")
        for f in aimed["trace"]["frames"]:
            f["me"][3] = 90.0  # looking at him
        ms = [{"map": "de_dust2", "lost_duels": [aimed, duel(), duel(traced=False)]},
              {"map": "de_mirage", "lost_duels": None}, {"lost_duels": [duel()]}]
        out = xr.spots(ms)
        self.assertEqual(list(out), ["de_dust2"])
        self.assertEqual([s["label"] for s in out["de_dust2"]], ["Long A vs Long Doors", "Mid vs Long Doors"])


class FairTest(unittest.TestCase):
    @staticmethod
    def at(kx: float, ky: float, kz: float, frames: bool = True) -> dict:
        return {"me": {"pos": [9999.0, 0.0, 0.0]}, "killer": {"pos": [kx, ky, kz]},
                "me_frames": [[0.0, 9999.0, 0.0, 0.0, 0.0, 0.0], [1.5, 0.0, 0.0, 0.0, 0.0, 0.0]] if frames else []}

    def test_near_and_steep_spots_out(self) -> None:
        self.assertTrue(xr.fair(self.at(200.0, 0.0, 0.0)))     # from where he stood at contact
        self.assertFalse(xr.fair(self.at(98.0, 0.0, -3.0)))    # Lower Tunnel vs Lower Tunnel
        self.assertFalse(xr.fair(self.at(152.0, 0.0, 225.0)))  # Under A vs Under A
        self.assertFalse(xr.fair(self.at(548.0, 0.0, 255.0)))  # CT Spawn vs A site: 25 degrees up
        self.assertTrue(xr.fair(self.at(2081.0, 0.0, 185.0)))  # Mid Doors vs Long A: 5 degrees
        self.assertFalse(xr.fair(self.at(9999.0, 100.0, 0.0, frames=False)))  # no path: his start

    def test_spots_and_session_leave_them_out(self) -> None:
        near = duel()
        for f in near["trace"]["frames"]:
            f["killer"][1] = 150.0
        self.assertEqual(xr.spots([{"map": "de_dust2", "lost_duels": [near]}]), {})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            xr.write([{"map": "de_dust2", "lost_duels": [duel()]}], out)
            f = xr.spot_file("de_dust2", out)
            f.write_text(json.dumps(json.loads(f.read_text()) + [self.at(98.0, 0.0, 0.0)]))  # a file from before
            self.assertEqual(len(xr.session("de_dust2", out, run_len=3, rows=[])["spots"]), 1)


class FileTest(unittest.TestCase):
    def test_write_maps_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "xhair"
            files = xr.write([{"map": "de_dust2", "lost_duels": [duel()]}], out)
            self.assertEqual(files, [out / "xhair_de_dust2.json"])
            self.assertEqual(xr.maps(["de_mirage", "de_dust2"], out), ["de_dust2"])
            s = xr.session("de_dust2", out, run_len=3, rows=[])
            self.assertEqual(s["run_len"], 3)
            self.assertEqual(s["height_tol"], xr.HEIGHT_TOL)
            self.assertEqual(len(s["spots"]), 1)

    def test_write_loads_matches_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(xr.setups, "load_matches", return_value=[]) as load:
            self.assertEqual(xr.write(None, Path(tmp)), [])
            load.assert_called_once()

    def test_main_prints_files(self) -> None:
        with mock.patch.object(xr, "write", return_value=[Path("/x/a.json")]), \
                mock.patch("builtins.print") as pr:
            xr.main()
        pr.assert_called_once_with(Path("/x/a.json"))


def rep(won: bool = True, hits: int = 1, head: int = 1, off: float | None = 3.0, t: float = 100.0) -> dict:
    return {"t": t, "result": "won" if won else "lost", "won": won, "hits": hits, "head_hits": head,
            "off_deg": off, "match_deg": 20.0}


class ScoreTest(unittest.TestCase):
    def test_clean_runs_and_median(self) -> None:
        rs = [rep(off=float(i)) for i in range(5)] + [rep(off=9.0), rep(head=0), rep(), rep(), rep()]
        g = xr.score(rs)
        self.assertEqual(g["reps"], 10)
        self.assertEqual(g["runs"], 2)
        self.assertEqual(g["clean_runs"], 1)
        self.assertEqual(g["xhair_deg"], 3.0)
        self.assertEqual(g["match_deg"], 20.0)
        self.assertEqual(g["head_pct"], 90.0)
        self.assertEqual(g["won_pct"], 90.0)  # the kill with no head hit is a spray (idea 1797519772-4)
        self.assertFalse(g["complete"])

    def test_few_reps_no_median_until_the_end(self) -> None:
        rs = [rep(off=2.0), rep(off=4.0), rep(won=False, hits=0, head=0, off=None)]
        g = xr.score(rs)
        self.assertIsNone(g["xhair_deg"])
        self.assertEqual(g["clean_runs"], 0)
        g = xr.score(rs + [{"t": 200.0, "event": "complete", "reps": 3, "spots": 2}])
        self.assertEqual(g["xhair_deg"], 3.0)
        self.assertTrue(g["complete"])
        self.assertEqual(g["ended_t"], 200.0)

    def test_nothing(self) -> None:
        g = xr.score([])
        self.assertIsNone(g["clean_runs"])
        self.assertIsNone(g["won_pct"])
        self.assertIsNone(g["head_pct"])
        self.assertIsNone(g["xhair_deg"])
        self.assertIsNone(xr.median([]))

    def test_windows(self) -> None:
        rs = [rep(t=100.0), rep(t=500.0)]
        self.assertEqual(xr.score(rs, wins=[(90.0, 110.0)])["reps"], 1)

    def test_clean(self) -> None:
        self.assertTrue(xr.clean(rep()))
        self.assertFalse(xr.clean(rep(won=False)))
        self.assertFalse(xr.clean(rep(hits=0, head=0)))
        self.assertFalse(xr.clean(rep(hits=2, head=1)))

    def test_height(self) -> None:
        self.assertTrue(xr.clean(rep() | {"height_off": -11.0}))
        self.assertFalse(xr.clean(rep() | {"height_off": 13.0}))
        failed = rep(won=False, hits=0, head=0) | {"result": "height", "height_off": -30.0}
        self.assertFalse(xr.height_kept(failed))
        g = xr.score([rep(), rep() | {"height_off": 2.0}, failed])
        self.assertEqual(g["height_pct"], 50.0)
        self.assertIsNone(xr.score([rep()])["height_pct"])

    def test_self_test_checks_height(self) -> None:
        checks = dict(xr.test_checks([rep() | {"height_off": 4.0}]))
        self.assertTrue(checks["crosshair height measured"])
        self.assertFalse(dict(xr.test_checks([rep()]))["crosshair height measured"])


if __name__ == "__main__":
    unittest.main()
