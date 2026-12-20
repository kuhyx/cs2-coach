"""tools/peekserver/nadecal.py: the book lineups' bursts from the test server's throws."""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from coach import nadedrill, nadetest, serverdrills

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("nadecal", REPO / "tools" / "peekserver" / "nadecal.py")
CAL = importlib.util.module_from_spec(_SPEC)
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]):
    _SPEC.loader.exec_module(CAL)


def lineup(name: str, how: str = "throw", approx=(1000, 0)) -> dict:
    return {"id": name, "side": "T", "nade": "smokegrenade", "name": name, "how": how,
            "pos": [0.0, 0.0, 64.0], "ang": [-20.0, 0.0], "approx": list(approx), "land": None}


BOOK = {"_about": "x", "de_mirage": [lineup("Window"), lineup("Jungle", "jumpthrow"), lineup("Stairs")]}


def row(label: str, first: bool, land) -> dict:
    return {"label": label, "first": first, "land": land, "landed": True, "result": "landed"}


ROWS = [row("T Window (stand still, left click)", True, [1.0, 0.0, 0.0]),
        row("T Window (stand still, left click)", False, [1010.04, 0.0, 5.0]),
        row("T Jungle (jumpthrow)", False, [3000.0, 0.0, 0.0]),
        row("T Stairs (stand still, left click)", False, None), {"event": "complete"}]


class NadecalTest(unittest.TestCase):
    def test_staged_aims_at_the_radar_spot(self) -> None:
        ss = CAL.staged("de_mirage", BOOK)
        self.assertEqual([s["land"] for s in ss], [[1000, 0, 64.0]] * 3)
        self.assertEqual(ss[1]["vel"], [0.0, 0.0, nadedrill.JUMP_VZ])
        self.assertEqual(CAL.staged("de_nuke", BOOK), [])
        with tempfile.TemporaryDirectory() as tmp:
            opts = CAL.stage("de_mirage", BOOK)(Path(tmp), 2)
            self.assertEqual(len(json.loads((opts["folder"] / "nades_de_mirage.json").read_text())), 3)
            self.assertEqual((opts["tries"], opts["laps"], opts["every"]), (2, 1, True))

    def test_bursts_and_apply(self) -> None:
        got = CAL.bursts(ROWS)
        self.assertEqual(sorted(got), ["T Jungle (jumpthrow)", "T Window (stand still, left click)"])
        book = json.loads(json.dumps(BOOK))
        said: list[str] = []
        book["de_mirage"][1]["land"] = [1.0, 2.0, 3.0]   # an old burst a FAR one replaces
        self.assertEqual(CAL.apply("de_mirage", book, got, said.append), 1)
        self.assertEqual([e["land"] for e in book["de_mirage"]], [[1010.0, 0.0, 5.0], None, None])
        self.assertEqual(said, ["  T Window (stand still, left click): 10 from its radar spot",
                                "  T Jungle (jumpthrow): 2000 from its radar spot  << FAR, not kept: check it by hand",
                                "  no burst: T Stairs (stand still, left click)"])

    def test_apply_keeps_an_imported_burst(self) -> None:
        """A lineup of tools/lineups_import.py (no "approx") keeps cs2util's burst: only compared."""
        e = {k: v for k, v in lineup("Window").items() if k != "approx"} | {"land": [1000.0, 0.0, 0.0]}
        book = {"de_mirage": [e, {**e, "name": "Jungle", "how": "jumpthrow"}]}
        said: list[str] = []
        self.assertEqual(CAL.apply("de_mirage", book, CAL.bursts(ROWS), said.append), 1)
        self.assertEqual([x["land"] for x in book["de_mirage"]], [[1000.0, 0.0, 0.0]] * 2)
        self.assertEqual(said, ["  T Window (stand still, left click): 10 from cs2util's burst",
                                "  T Jungle (jumpthrow): 2000 from cs2util's burst  << FAR: check it by hand"])

    def test_first_bounces_from_the_on_angle_throw(self) -> None:
        rows = [{**ROWS[0], "first_bounce": [9.0, 9.0, 9.0]}, {**ROWS[1], "first_bounce": [500.0, 0.0, 0.0]},
                {**ROWS[2], "first_bounce": None}, {"event": "x", "first_bounce": [1.0, 1.0, 1.0]}]
        got = CAL.first_bounces(rows)
        self.assertEqual(got, {"T Window (stand still, left click)": [500.0, 0.0, 0.0]})
        book = json.loads(json.dumps(BOOK))
        CAL.apply("de_mirage", book, CAL.bursts(ROWS), [].append, firsts=got)
        self.assertEqual([e.get("first_bounce") for e in book["de_mirage"]], [[500.0, 0.0, 0.0], None, None])

    def test_save_one_lineup_a_line_in_small_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "b"
            big = [{**lineup(f"L{i}"), "pad": "x" * 2000} for i in range(13)]
            CAL.save({**BOOK, "de_dust2": [lineup("Xbox")], "de_nuke": big}, f)   # "_about": no list, not saved
            self.assertEqual(nadedrill.load_book(f), {"de_dust2": [lineup("Xbox")], "de_mirage": BOOK["de_mirage"],
                                                      "de_nuke": big})
            self.assertEqual(len((f / "de_mirage-01.json").read_text().splitlines()), 5)
            self.assertEqual(sorted(x.name for x in f.glob("de_nuke-*")), ["de_nuke-01.json", "de_nuke-02.json", "de_nuke-03.json"])
            self.assertTrue(all(x.stat().st_size <= 15000 for x in f.iterdir()))
            CAL.save({"de_nuke": big[:1]}, f)   # a map saved again: its old files gone
            self.assertEqual(sorted(x.name for x in f.glob("de_nuke-*")), ["de_nuke-01.json"])

    def test_main_runs_the_selftest_on_the_map_and_saves(self) -> None:
        seen = {}

        def e2e_main(argv):
            sd = serverdrills.DRILLS["nades"]
            seen["argv"], seen["map"] = argv, sd.selftest.map
            CAL.e2e.checks("nades", {"server": "sid"}, None)
            CAL.e2e.checks("nades", {}, None)
            return 1

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(CAL.e2e, "main", e2e_main), \
                mock.patch.object(CAL.e2e, "checks", return_value=[]), \
                mock.patch.object(CAL.nadeplan, "past_rows", return_value=[]), \
                mock.patch.object(serverdrills, "rows", return_value=ROWS), redirect_stdout(io.StringIO()) as out:
            f = Path(tmp) / "b"
            CAL.save(BOOK, f)
            self.assertEqual(CAL.main(["de_mirage", "--minutes", "5"], f), 1)   # Stairs got none
            self.assertEqual(nadedrill.load_book(f)["de_mirage"][0]["land"], [1010.0, 0.0, 5.0])
            self.assertEqual(seen, {"argv": ["--drill", "nades", "--minutes", "5.0"], "map": "de_mirage"})
            self.assertEqual(serverdrills.DRILLS["nades"].selftest.map, nadetest.TEST_MAP)   # put back
            self.assertIn("1 of 3 lineups on de_mirage got their burst", out.getvalue())
            self.assertEqual(CAL.main(["de_nuke"], f), 1)
            with mock.patch.object(serverdrills, "rows", return_value=[]):
                CAL.save(BOOK, f)
                self.assertEqual(CAL.main(["de_mirage"], f), 1)
                self.assertIsNone(nadedrill.load_book(f)["de_mirage"][0]["land"])   # nothing to save
            with mock.patch.object(serverdrills, "rows", return_value=[
                    row(f"T {n} (stand still, left click)", False, [1000.0, 0.0, 0.0]) for n in ("Window", "Stairs")]
                    + [row("T Jungle (jumpthrow)", False, [1000.0, 0.0, 0.0])]):
                self.assertEqual(CAL.main(["de_mirage"], f), 0)
            with mock.patch.object(nadedrill, "BOOK", f):
                self.assertEqual(CAL.main(["de_mirage"]), 1)


if __name__ == "__main__":
    unittest.main()
