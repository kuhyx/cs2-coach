"""Idea 1797521996-5: a dropped spray session's sprays are kept; the next session goes on from them."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from coach import history
from coach import spraydrill as sp

DAY = "2026-12-17"


def rep(spot: int, result: str = "spray", **kw: object) -> dict:
    return {"t": 1.0, "session": "s", "spot": spot, "weapon": "weapon_famas", "result": result, "bullets": 25,
            "hits": 8, "hits_first10": 7, "hits_of_10": 3, "tens": [7, 1, 0], "miss": [[1.0, 2.0]]} | kw


def line(why: str, rows: list[dict], mp: str = "de_mirage", day: str = DAY, server: str | None = "1-de_mirage",
         verified: bool = False, drill: str = "spray") -> dict:
    return {"drill": drill, "date": day, "why": why, "map": mp, "server": server, "rows": rows,
            "evidence": {"verified": verified}}


class CarryTest(unittest.TestCase):
    def test_a_dropped_session_carries_its_whole_sprays_and_spot(self) -> None:
        # review 1797521996: 1 scored spray and 2 moved ones on spot 1, dropped at 77 s
        h = [line("dropped", [{"event": "ready"}, rep(1), rep(1, "moved"), rep(1, "moved")])]
        c = sp.carry(h, "de_mirage", DAY)["carry"]
        self.assertEqual((c["from"], c["spot"], c["here"], len(c["reps"])), (["1-de_mirage"], 1, 1, 1))
        self.assertEqual(set(c["reps"][0]), set(sp.CARRY_KEYS) - {"perfect", "speed"})  # no miss, tens
        self.assertEqual(c["reps"][0]["hits_first10"], 7)

    def test_the_chain_goes_back_to_the_last_verified_session_that_day(self) -> None:
        old = {k: v for k, v in rep(2).items() if k != "hits_first10"} | {"tens": [5, 2]}  # before hits_first10
        h = [line("dropped", [rep(9)], day="2026-12-16"),          # another day
             line("logged", [rep(4)], verified=True),               # verified: the chain stops
             line("dropped", [rep(1), rep(2)], server="a"),
             line("no_server", [], server=None),                    # never booted: nothing, no id
             line("dropped", [rep(5)], drill="xhair"),               # another drill
             line("partial", [{"event": "carried", "reps": [rep(1)]}, old, rep(2, "released", bullets=3), rep(2)], server="b")]
        c = sp.carry(h, "de_mirage", DAY)["carry"]
        self.assertEqual(c["from"], ["a", "b"])
        self.assertEqual([r["hits_first10"] for r in c["reps"]], [7, 7, 5, 7])  # the carried row not twice
        self.assertEqual((c["spot"], c["here"]), (2, 3))  # 3 sprays on spot 2 since spot 1, across both
        self.assertEqual(sp.carry(h, "de_dust2", DAY), {})  # another map: its spots differ
        self.assertEqual(sp.carry(h[:2], "de_mirage", DAY), {})
        self.assertEqual(sp.carry(h + [line("logged", [rep(1)])], "de_mirage", DAY), {})
        self.assertEqual(sp.carry([line("crashed", [rep(1)]), line("dropped", [rep(2)], mp="de_dust2")],
                                  "de_mirage", DAY), {})  # a session on another map in between ends it

    def test_no_spray_no_carry(self) -> None:
        self.assertEqual(sp.carry([line("dropped", [rep(1, "moved"), rep(1, "released")])], "de_mirage", DAY), {})
        self.assertEqual(sp.carry([], "de_mirage", DAY), {})

    def test_a_spot_less_row_starts_at_spot_1(self) -> None:
        r = {k: v for k, v in rep(1).items() if k != "spot"}
        self.assertEqual(sp.carry([line("dropped", [r])], "de_mirage", DAY)["carry"]["spot"], 1)

    def test_history_resume_gives_spray_its_carry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "history.jsonl"
            f.write_text(json.dumps(line("dropped", [rep(3)])) + "\n")
            self.assertEqual(history.resume("spray", "de_mirage", DAY, f)["carry"]["spot"], 3)
            self.assertEqual(history.resume("spray", "de_mirage", "2026-12-18", f), {})
            out = Path(tmp)
            sp.spot_file("de_mirage", out).write_text("[]")
            self.assertNotIn("carry", sp.session("de_mirage", out))
            c = history.resume("spray", "de_mirage", DAY, f)["carry"]
            self.assertEqual(sp.session("de_mirage", out, carry=c)["carry"], c)


class ScoreTest(unittest.TestCase):
    def test_carried_sprays_count_toward_the_session(self) -> None:
        carried = {"t": 0.0, "event": "carried", "reps": [rep(1, hits_first10=4), rep(1, "moved")]}
        own = [rep(1, t=float(i), hits_first10=8) for i in range(2, 6)]
        g = sp.score([{"event": "carried", "reps": [rep(1)] * 9}, carried] + own, [(1.0, 10.0)], slack=0)
        self.assertEqual((g["sprays"], g["carried"], g["per_spray"]), (5, 1, [4, 8, 8, 8, 8]))
        self.assertEqual(g["hits_first10"], 8)
        g = sp.score(own)
        self.assertEqual((g["sprays"], g["carried"]), (4, 0))
        self.assertEqual(sp.score([{"event": "carried", "reps": "?"}] + own)["carried"], 0)


class SelfTestTest(unittest.TestCase):
    def test_the_self_test_carries_one_spray(self) -> None:
        name = "a dropped session's spray was carried in: the tally went on from it"
        self.assertEqual(sp.TEST_CARRY["reps"][0]["result"], "spray")
        self.assertTrue(dict(sp.test_checks([rep(1, tally=2), rep(1, "moved"), rep(2, tally=3)]))[name])
        for bad in ([], [rep(1, tally=1)], [rep(1)], [rep(1, tally=2), rep(1, tally=2)]):
            self.assertFalse(dict(sp.test_checks(bad))[name], bad)


if __name__ == "__main__":
    unittest.main()
