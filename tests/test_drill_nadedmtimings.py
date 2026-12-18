"""coach.nadedrill, coach.timingsdrill: spots from his throws and rounds; sessions; scores (coach.dmdrill: tests/test_dmdrill.py)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import nadedrill as nd
from coach import nadeplan, nadetest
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
                mock.patch.object(nd, "BOOK", Path("/nonexistent/book")):
            self.assertEqual(list(nd.spots([{"map": "de_dust2", "throws": THROWS[:3]}])), ["de_dust2"])

    def test_title(self) -> None:
        self.assertEqual(nd.title("a-site-cross-smoke"), "A Site Cross Smoke")
        self.assertEqual(nd.title("Xbox Smoke"), "Xbox Smoke")
        self.assertEqual(nd.title("CT-Spawn Smoke"), "CT-Spawn Smoke")

    def test_load_book(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)
            (f / "README.md").write_text("x")
            (f / "de_dust2-01.json").write_text(json.dumps(GOOD["de_dust2"][:1]))
            (f / "de_dust2-02.json").write_text(json.dumps(GOOD["de_dust2"][1:]))
            (f / "de_nuke-01.json").write_text("{")   # broken: skipped
            (f / "de_nuke-02.json").write_text("{}")   # no list: nothing
            (f / "de_vertigo-01.json").write_text(json.dumps(GOOD["de_vertigo"]))
            self.assertEqual(nd.load_book(f), {**GOOD, "de_nuke": []})
        self.assertEqual(nd.load_book(Path("/nonexistent")), {})
        self.assertEqual(nd.book_spot("de_dust2", lineup(land=None), [1.0, 2.0, 3.0])["land"], [1.0, 2.0, 3.0])

    def test_the_real_book(self) -> None:
        """drills/lineups/ (tools/lineups_import.py): every lineup has what the drill needs,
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

    def test_only_standing_and_crouched_lineups_are_taught(self) -> None:
        e = {"land": [0, 0, 0], "how": "throw"}
        self.assertTrue(nd.teachable(e))
        self.assertTrue(nd.teachable({**e, "move": "crouching", "how": "jumpthrow"}))
        self.assertFalse(nd.teachable({**e, "move": "W", "how": "jumpthrow"}))
        self.assertFalse(nd.teachable({**e, "move": "running_two_steps"}))
        self.assertFalse(nd.teachable({**e, "move": "other"}))
        self.assertFalse(nd.teachable({**e, "land": None}))

    def test_files_session_cfg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(nd.setups, "load_matches", return_value=[]):
            out = Path(tmp)
            self.assertEqual(nd.write([{"map": "de_dust2", "throws": THROWS}], out, BOOK, {})[0], out / "nades_de_dust2.json")
            self.assertEqual(nd.write(None, out, {}, {}), [])
            self.assertEqual(nd.maps(["de_dust2", "de_mirage"], out), ["de_dust2"])
            self.assertEqual(nd.session("de_dust2", out)["spots"], [])   # his habits: not offered
            nd.write([{"map": "de_dust2", "throws": THROWS}], out, BOOK, {"de_dust2": [lineup(), lineup(name="B")]})
            with mock.patch.object(nadeplan, "past_rows", return_value=[]):
                s = nd.session("de_dust2", out)
            self.assertEqual([(x["side"], x["source"], x["stage"]) for x in s["spots"]], [("T", "book", "learn")] * 2)
            self.assertEqual(s["plan"], {"spots": 2, "going": 0, "new": 2, "review": 0, "every": False})
            every = nd.session("de_dust2", out, every=True)   # the self-test's: all, on the spot
            self.assertEqual([x["stage"] for x in every["spots"]], ["aim"] * len(every["spots"]))
            self.assertGreater(len(every["spots"]), 2)
            self.assertEqual(every["plan"], {"spots": len(every["spots"]), "going": 0, "new": 0, "review": 0, "every": True})
            with self.assertRaises(ValueError):   # review 1797593309: never his real spot file
                nd.session("de_dust2", every=True)
            self.assertEqual((s["laps"], s["tries"], s["show_angles"], s["stuck_s"]), (1, 20, False, None))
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
                mock.patch.object(nd.gamelog, "LINEUPS", Path(tmp) / "l.json"), \
                mock.patch.object(nd, "BOOK", Path(tmp)):
            run = {**lineup(name="Run smoke"), "move": "running_one_step"}   # a book running throw: not replayed
            both = {**lineup(how="throw", name="Lob smoke"), "click": "both"}   # nor a weaker throw
            (Path(tmp) / "de_dust2-01.json").write_text(json.dumps([run, both, *GOOD["de_dust2"]]))
            opts = nadetest.test_stage(Path(tmp), 4)
            (Path(tmp) / "odd").mkdir()
            odd = nadetest.test_stage(Path(tmp) / "odd", 3)
            odd_ss = json.loads((odd["folder"] / "n_de_dust2.json").read_text())
            ss = json.loads((opts["folder"] / "n_de_dust2.json").read_text())
        # standing throws first (a jumpthrow, a weaker or a running one after), his habits (a
        # target near the formula's throw) before the book's (cs2util's real burst), smokes first
        self.assertEqual([(s["source"], s["nade"], s["count"], s.get("how")) for s in ss],
                         [("demo", "smokegrenade", 3, None), ("demo", "molotov", 3, None),
                          ("demo", "molotov", 3, None), ("book", "smokegrenade", 0, "throw"),
                          ("demo", "smokegrenade", 3, None)])   # the first again, to learn (n even)
        self.assertEqual([s.get("stage") for s in ss], [None] * 4 + ["learn"])
        self.assertTrue(ss[-1]["label"].endswith(" (learn)"))
        self.assertEqual([s.get("stage") for s in odd_ss], [None] * 3)   # n odd: no learn spot
        self.assertEqual((opts["tries"], opts["every"], opts["stuck"]), (3, True, 3.0))
        good = [{"spot": 1, "result": "landed", "landed": True, "first": True, "land": [1, 2, 3]},
                {"spot": 2, "result": "missed", "landed": False, "first": True, "how": "stuck", "land": None, "view": "blind"},
                {"spot": 2, "result": "missed", "landed": False, "first": False, "land": [1, 2, 3], "view": "hints"}]
        self.assertTrue(all(ok for _, ok in nadetest.test_checks(good)))
        self.assertFalse(any(ok for _, ok in nadetest.test_checks([])))
        unhelped = [*good[:2], {**good[2], "view": "blind"}]   # stuck, yet the next try no more help
        self.assertEqual([ok for _, ok in nadetest.test_checks(unhelped)], [True, True, True, False, True])
        learn = {"spot": 3, "landed": True, "first": True, "shown": True, "view": "learn", "stage": "learn", "land": [1, 2, 3]}
        self.assertTrue(all(ok for _, ok in nadetest.test_checks([*good, learn])))
        counted = {**learn, "shown": False, "view": "blind"}   # a learn spot's first throw counted
        self.assertFalse(nadetest.test_checks([*good, counted])[-1][1])


class MainTest(unittest.TestCase):
    def test_mains_print_files(self) -> None:
        for mod in (nd, td):
            with mock.patch.object(mod, "write", return_value=[Path("/x/a.json")]), mock.patch("builtins.print") as pr:
                mod.main()
            pr.assert_called_once_with(Path("/x/a.json"))


if __name__ == "__main__":
    unittest.main()
