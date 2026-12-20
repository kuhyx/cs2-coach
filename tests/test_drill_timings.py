"""coach.timingsdrill: routes from his rounds; sessions; the gate; the self-test."""
from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import paths, timingsdrill as td


def rnd(n: int, side: str, mid_at: float, dist: int) -> dict:
    return {"round": n, "side": side, "spawn": [0.0, 0.0, 0.0, 90.0, 0.0],
            "places": [["TSpawn", 0.0, 0, 0.0, 0.0, 0.0], ["Mid", mid_at, dist, dist, 0.0, 0.0], ["Near", 1.0, 100, 1, 0, 0]],
            "trail": [[0.0, 0.0, 0.0, 0.0], [1.0, dist / 2, 0.0, 0.0], [9.0, 9e3, 0.0, 0.0]]}


TMATCH = {"map": "de_dust2", "death_places": {"Mid": 3, "Near": 2, "TSpawn": 1},
          "paths": [rnd(0, "T", 6.0, 1000), rnd(1, "T", 3.0, 1500), rnd(2, "CT", 8.0, 2000), {"round": 3}]}


class TimingsTest(unittest.TestCase):
    def test_gate_needs_an_arrival_per_3_routes(self) -> None:
        """Review 1797511349: 18 timeouts counted as done. No arrival, or fewer than 1 per 3 routes: no."""
        def rows(*results: str) -> list[dict]:
            return [{"t": i, "route": i, "ok": x == "on pace", "secs": 9.0, "result": x} for i, x in enumerate(results)]
        g = td.score(rows(*["timeout"] * 9, "no_move"))
        self.assertEqual((g["arrivals"], g["need_arrivals"], td.gate(g)), (0, 3, "no arrivals"))
        self.assertEqual(td.gate(td.score([])), "no arrivals")
        self.assertEqual(td.gate(td.score(rows("slow", *["timeout"] * 5))), "1 arrivals, need 2 (1 per 3 routes)")
        self.assertIsNone(td.gate(td.score(rows("slow", "on pace", *["timeout"] * 4))))
        self.assertIsNone(td.gate(td.score(rows("timeout", "slow"))))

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

    def test_a_wander_is_no_route(self) -> None:
        """His real dust2 trail to Under A, 518 u from his spawn, was 6021 u (par 24 s, a straight run 2 s): no run
        could miss that par. A round that walked over MAX_DETOUR times the straight line is no route; a straighter round is."""
        wander = rnd(0, "T", 40.0, 3000)
        wander["places"][1][3] = 1000.0  # the place's entry is 1000 u from the spawn, the walk to it 3000 u
        self.assertEqual(td.routes([{"map": "de_dust2", "death_places": {"Mid": 1}, "paths": [wander]}]), {})
        out = td.routes([{"map": "de_dust2", "death_places": {"Mid": 1}, "paths": [wander, rnd(1, "T", 9.0, 1500)]}])
        self.assertEqual([(r["round"], r["path_len"]) for r in out["de_dust2"]], [(1, 1500)])

    def test_every_real_route_is_a_walk(self) -> None:
        """The routes built from his real matches (the main checkout's reports/matches, worktrees have none; not the
        data/timings the running coach rebuilds with its own code) each walk at most MAX_DETOUR times the straight
        line from their spawn to their target, and at least MIN_LEN."""
        ms = td.setups.load_matches(paths.main_root() / "reports" / "matches")
        if not ms:
            self.skipTest("no matches here")
        for mp, rs in td.routes(ms).items():
            for r in rs:
                straight = math.dist(r["start"]["pos"][:2], r["target"][:2])
                self.assertTrue(td.MIN_LEN <= r["path_len"] <= td.MAX_DETOUR * straight, (mp, r["label"], r["path_len"], straight))

    def test_files_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(td.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(td.write([TMATCH], out), [out / "timings_de_dust2.json"])
            self.assertEqual(td.write(None, out), [])
            self.assertEqual(td.maps(["de_dust2", "de_mirage"], out), ["de_dust2"])
            s = td.session("de_dust2", out)
        self.assertEqual((s["laps"], s["per_route"], s["countdown"], s["test_still"], len(s["routes"])), (1, 2, 3, 0, 2))
        self.assertIn('bind "F6" "css_timing_again"', td.client_cfg())

    def test_score(self) -> None:
        rs = [{"t": 1, "route": 1, "label": "A", "ok": True, "secs": 5.0, "result": "on pace"},
              {"t": 2, "route": 1, "label": "A", "ok": True, "secs": 4.0, "result": "on pace"},
              {"t": 3, "route": 2, "ok": False, "secs": 30.0, "result": "timeout"},
              {"t": 4, "route": 2, "ok": False, "secs": 9.0, "result": "slow"}, {"event": "timeup", "t": 5}]
        g = td.score(rs)
        self.assertEqual((g["runs"], g["on_pace"], g["on_pace_pct"], g["timings_recalled"], g["best"], g["ended"]),
                         (4, 2, 50.0, 1, {"A": 4.0, "2": 9.0}, "timeup"))

    def test_score_no_move_is_no_run_and_afk_ends(self) -> None:
        """Never moved from the spawn (frozen or away): no run, no timeout; two in a row end it (afk)."""
        still = {"t": 1, "route": 1, "label": "A", "ok": False, "secs": 3.0, "result": "no_move"}
        g = td.score([still, {**still, "t": 2}, {"event": "afk", "t": 3}])
        self.assertEqual((g["runs"], g["no_move"], g["on_pace_pct"], g["best"], g["complete"], g["ended"]),
                         (0, 2, None, {}, False, "afk"))
        self.assertEqual(td.score([still, {**still, "result": "on pace", "ok": True}])["runs"], 1)
        self.assertIsNone(td.score([], wins=[(0, 1)])["timings_recalled"])

    def test_selftest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(td, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"t_{mp}.json"), \
                mock.patch.object(td.setups, "load_matches", return_value=[TMATCH]):
            opts = td.test_stage(Path(tmp), 1)
            rs = json.loads((opts["folder"] / "t_de_dust2.json").read_text())
        self.assertEqual(([r["par_s"] for r in rs], opts["per_route"], opts["still"]), ([4.0], 1, 1))
        walk = {"move": ["WALK/WALK", "WALK/WALK"], "walk_u": 110.0, "hud_lines": 1}
        still = {"result": "no_move", "ok": False, "secs": 3.0, **walk, "walk_u": 0.0, "hud_result": "You didn't move: this run again"}
        good = {"result": "on pace", "ok": True, "secs": 4.1, **walk, "hud_result": "ON PACE 4.1s"}
        self.assertTrue(all(ok for _, ok in td.test_checks([still, good])))
        stuck = dict(td.test_checks([still, {**good, "move": ["WALK/WALK", "NONE/NONE"], "walk_u": 0.0}]))
        self.assertFalse(stuck["unfrozen: MoveType WALK on the first run tick and 0.5 s in"])
        self.assertFalse(stuck["the pushed bot walked out of its spawn in 0.5 s"])
        self.assertTrue(stuck["a run reached its place on pace"])
        self.assertFalse(any(ok for _, ok in td.test_checks([])))
        checks = dict(td.test_checks([still, {"result": "timeout", "ok": False, "secs": 14.1},
                                      good]))
        self.assertFalse(checks["standing still paused the run (no_move), no timeout"])
        self.assertFalse(dict(td.test_checks([still]))["a run reached its place on pace"])


if __name__ == "__main__":
    unittest.main()
