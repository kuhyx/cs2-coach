"""coach.nadedrill, coach.timingsdrill: spots from his throws and rounds; sessions; scores (coach.dmdrill: tests/test_dmdrill.py)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadedrill as nd
from coach import serverdrills as nd_serverdrills
from coach import timingsdrill as td


def throw(nade="smokegrenade", land=(100.0, 0.0, 0.0), side="T", x=0.0, place="LongDoors") -> dict:
    return {"nade": nade, "side": side, "place": place, "from": [x, 0.0, 0.0, 45.0, -10.0], "vel": [1.0, 0.0, 0.0],
            "land": list(land) if land else None, "air_s": 2.0}


THROWS = [throw(), throw(land=(140.0, 0.0, 0.0), x=5.0), throw(land=(120.0, 0.0, 0.0), x=9.0), throw(land=(400.0, 0.0, 0.0)),
          throw(land=None), throw("decoy"), *[throw("incgrenade", side="CT")] * 3, *[throw("molotov", side="T")] * 3,
          throw("flashbang", side="CT")]
BOOK = {"de_dust2": [{"nade": "smokegrenade", "pos": [120.0, 0.0, 0.0]}, {"nade": "hegrenade", "pos": [9e3, 0, 0]},
                     {"nade": "decoy", "pos": [0, 0, 0]}],
        "de_nuke": [{"nade": "flashbang", "pos": [0, 0, 0]}]}


def lineup(side="T", how="jumpthrow", land=(5e3, 0.0, 0.0), name="Xbox smoke") -> dict:
    return {"id": name.lower(), "side": side, "nade": "smokegrenade", "name": name, "how": how,
            "pos": [1.0, 2.0, 3.0], "ang": [-10.0, 90.0], "approx": [4e3, 0], "land": list(land) if land else None}


GOOD = {"de_dust2": [lineup(), lineup("CT", "throw", name="Mid smoke"), lineup(land=None, name="Raw")],
        "de_vertigo": [lineup(name="Ramp smoke")]}


class NadeTest(unittest.TestCase):
    def test_spots(self) -> None:
        out = nd.spots([{"map": "de_dust2", "throws": THROWS}, {"throws": THROWS}, {"map": "de_inferno"}], BOOK, GOOD)
        self.assertEqual(sorted(out), ["de_dust2", "de_nuke", "de_vertigo"])
        ss = out["de_dust2"]
        # the book first (one with no burst yet left out), aimed and thrown as the book says
        self.assertEqual([(s["source"], s["side"], s["label"]) for s in ss[:2]],
                         [("book", "T", "T Xbox smoke (jumpthrow)"), ("book", "CT", "CT Mid smoke (stand still, left click)")])
        self.assertEqual((ss[0]["vel"], ss[1]["vel"], ss[0]["pos"], ss[0]["ang"], ss[0]["land"]),
                         ([0.0, 0.0, nd.JUMP_VZ], [0.0, 0.0, 0.0], [1.0, 2.0, 3.0], [-10.0, 90.0], [5e3, 0.0, 0.0]))
        # then his habits (3 throws or more; the 1-throw smoke at 400 and the flash were improvised)
        first = ss[2]
        self.assertEqual((first["nade"], first["count"], first["land"], first["learned"]), ("smokegrenade", 3, [120.0, 0.0, 0.0], True))
        self.assertEqual((first["pos"], first["ang"], first["label"]), ([9.0, 0.0, 0.0], [-10.0, 45.0], "T smoke from Long Doors"))
        self.assertEqual([(s["nade"], s["side"], s["weapon"]) for s in ss[3:5]],
                         [("molotov", "CT", "weapon_incgrenade"), ("molotov", "T", "weapon_molotov")])
        self.assertEqual((ss[-1]["source"], ss[-1]["pos"], ss[-1]["nade"]), ("lineups", None, "hegrenade"))
        self.assertEqual(len(ss), 6)
        with mock.patch.object(nd.gamelog, "LINEUPS", Path("/nonexistent/lineups.json")), \
                mock.patch.object(nd, "BOOK", Path("/nonexistent/book.json")):
            self.assertEqual(list(nd.spots([{"map": "de_dust2", "throws": THROWS[:3]}])), ["de_dust2"])

    def test_load_book(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "b.json"
            f.write_text(json.dumps({"_about": "x", **GOOD}))
            self.assertEqual(nd.load_book(f), GOOD)
            f.write_text("{")
            self.assertEqual(nd.load_book(f), {})
        self.assertEqual(nd.load_book(Path("/nonexistent")), {})
        self.assertEqual(nd.book_spot("de_dust2", lineup(land=None), [1.0, 2.0, 3.0])["land"], [1.0, 2.0, 3.0])

    def test_the_real_book(self) -> None:
        """drills/lineups.json (tools/lineups_import.py): every lineup has what the drill needs,
        all of the drill's maps have dozens, and a spot's label (its rows go by it) is unique."""
        book = nd.load_book()
        self.assertTrue({"de_mirage", "de_dust2", "de_inferno"} <= set(book))
        for mp, es in book.items():
            spots = [nd.book_spot(mp, e) for e in es]
            self.assertEqual(len({s["label"] for s in spots}), len(es), mp)
            self.assertGreater(sum(s["nade"] == "smokegrenade" for s in spots), 20, mp)
            for e, s in zip(es, spots):
                self.assertIn(s["nade"], nd.ORDER)
                self.assertIn(e["side"], ("T", "CT"))
                self.assertEqual((len(e["pos"]), len(e["ang"]), len(e["land"])), (3, 2, 3))

    def test_how_text(self) -> None:
        self.assertEqual(nd.how_text({"how": "throw"}), "stand still, left click")
        self.assertEqual(nd.how_text({"how": "jumpthrow", "move": "standing", "click": "left"}), "jumpthrow")
        self.assertEqual(nd.how_text({"how": "jumpthrow", "move": "W", "click": "left"}), "hold W, jumpthrow")
        self.assertEqual(nd.how_text({"how": "throw", "move": "standing", "click": "right"}), "stand still, throw, right click")
        self.assertEqual(nd.how_text({"how": "throw", "move": "running", "click": "left"}), "run, throw")

    def test_a_lineup_only_its_video_explains_is_left_out(self) -> None:
        e = {"land": [0, 0, 0], "how": "throw"}
        self.assertTrue(nd.teachable(e))
        self.assertTrue(nd.teachable({**e, "move": "running_two_steps"}))
        self.assertFalse(nd.teachable({**e, "move": "other"}))
        self.assertFalse(nd.teachable({**e, "land": None}))

    def test_past_rows(self) -> None:
        """The plugin's results.jsonl: the map's rows with a label; a broken line or none at all, skipped."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(nd_serverdrills, "folder", return_value=Path(tmp)):
                self.assertEqual(nd.past_rows("de_mirage"), [])   # no file yet
                (Path(tmp) / "results.jsonl").write_text("\n".join([
                    json.dumps({"map": "de_mirage", "label": "a", "first": True}), "{broken",
                    json.dumps({"map": "de_dust2", "label": "b"}), json.dumps({"map": "de_mirage", "event": "complete"}),
                    json.dumps([1])]))
                self.assertEqual(nd.past_rows("de_mirage"), [{"map": "de_mirage", "label": "a", "first": True}])

    def test_rotation_offers_the_unlanded_first(self) -> None:
        def s(label, src="book", diff="medium"):
            return {"label": label, "source": src, "difficulty": diff, "side": "T"}
        ss = [s("a"), s("b"), s("c", diff="easy"), s("mine", "demo")]
        rows = [{"label": "a", "first": True, "landed": True}, {"label": "b", "first": True, "landed": False},
                {"label": "c", "first": True, "shown": True, "landed": True}]  # shown: not landed by himself
        self.assertEqual([x["label"] for x in nd.rotation(ss, rows)], ["c", "b", "a", "mine"])
        self.assertEqual([x["label"] for x in nd.rotation(ss, [])], ["c", "a", "b", "mine"])

    def test_files_session_cfg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(nd.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(nd.write([{"map": "de_dust2", "throws": THROWS}], out, BOOK, {})[0], out / "nades_de_dust2.json")
            self.assertEqual(nd.write(None, out, {}, {}), [])
            self.assertEqual(nd.maps(["de_dust2", "de_mirage"], out), ["de_dust2"])
            s = nd.session("de_dust2", out, per_side=1)
            self.assertEqual([x["side"] for x in s["spots"]], ["T", "CT"])
            self.assertEqual((s["laps"], s["tries"], s["show_angles"]), (1, 3, False))
            self.assertEqual(len(nd.session("de_dust2", out, per_side=2)["spots"]), 4)  # topped up with practice
            # every book lineup of a side, habits only up to per_side
            nd.write([{"map": "de_dust2", "throws": THROWS}], out, BOOK, {"de_dust2": [lineup(), lineup(name="B")]})
            s = nd.session("de_dust2", out, per_side=2)
            self.assertEqual([(x["side"], x["source"]) for x in s["spots"]],
                             [("T", "book"), ("T", "book"), ("CT", "demo"), (None, "lineups")])
        self.assertIn('bind "F8" "css_nade_show"', nd.client_cfg())

    def test_score(self) -> None:
        rs = [{"t": 1, "landed": True, "first": True, "dist": 10.0}, {"t": 2, "landed": False, "first": True, "dist": 300},
              {"t": 3, "landed": True, "first": True, "shown": True}, {"t": 4, "landed": True, "first": False},
              {"t": 5, "event": "complete"}]
        g = nd.score(rs)
        self.assertEqual((g["throws"], g["tried"], g["landed_of_5"], g["landed_pct"], g["dist"], g["complete"]),
                         (4, 2, 1, 50.0, 155.0, True))
        self.assertIsNone(nd.score([], wins=[(0, 1)])["landed_of_5"])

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

    def test_selftest(self) -> None:
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(nd, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"n_{mp}.json"), \
                mock.patch.object(nd.setups, "load_matches", return_value=[{"map": "de_dust2", "throws": [run, *THROWS]}]), \
                mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"), \
                mock.patch.object(nd, "BOOK", Path(tmp) / "b.json"):
            (Path(tmp) / "b.json").write_text(json.dumps(GOOD))
            opts = nd.test_stage(Path(tmp), 4)
            ss = json.loads((opts["folder"] / "n_de_dust2.json").read_text())
        # the book's first (its burst is this very throw's), then his habits, smokes first
        self.assertEqual([(s["source"], s["nade"], s["count"]) for s in ss],
                         [("book", "smokegrenade", 0), ("book", "smokegrenade", 0), ("demo", "smokegrenade", 3),
                          ("demo", "molotov", 3)])
        self.assertEqual((opts["tries"], opts["per_side"]), (2, 4))
        good = [{"result": "landed", "landed": True, "first": True, "land": [1, 2, 3]},
                {"result": "missed", "landed": False, "first": True, "land": [1, 2, 3]}]
        self.assertTrue(all(ok for _, ok in nd.test_checks(good)))
        self.assertFalse(any(ok for _, ok in nd.test_checks([])))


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
        run = {**throw(land=(900.0, 0.0, 0.0)), "vel": [200.0, 0.0, 0.0]}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(td, "spot_file", side_effect=lambda mp, folder=Path(tmp) / "none": folder / f"t_{mp}.json"), \
                mock.patch.object(td.setups, "load_matches", return_value=[TMATCH]):
            opts = td.test_stage(Path(tmp), 1)
            rs = json.loads((opts["folder"] / "t_de_dust2.json").read_text())
        self.assertEqual(([r["par_s"] for r in rs], opts["per_route"], opts["still"]), ([4.0], 1, 1))
        walk = {"move": ["WALK/WALK", "WALK/WALK"], "walk_u": 110.0}
        still = {"result": "no_move", "ok": False, "secs": 3.0, **walk, "walk_u": 0.0}
        good = {"result": "on pace", "ok": True, "secs": 4.1, **walk}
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


class MainTest(unittest.TestCase):
    def test_mains_print_files(self) -> None:
        for mod in (nd, td):
            with mock.patch.object(mod, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
                mod.main()
            pr.assert_called_once_with(Path("/x/a.json"))


if __name__ == "__main__":
    unittest.main()
