"""coach.strafeflow's levels (review 1797520644: harder once he's consistent): normal, fast, chain;
his level and best streak per level from the plugin's past rows; clean_pct on the 0.15 s standard."""
from __future__ import annotations

import json
import os
import unittest
import unittest.mock
from pathlib import Path
from tempfile import TemporaryDirectory

from coach import serverdrills
from coach import strafeflow as F
from coach import strafeflowaxis as A
from coach import strafeflowsync as S
from tests.test_strafeflow import named, played, stop


def at(level: int, result: str, streak: int, ms: int | None = 90, t: float = 100.0) -> dict:
    return {**stop(result, streak, ms, t=t), "level": level, "name": F.LEVELS[level]}


class PastRowsTest(unittest.TestCase):
    def test_every_session_s_rows_from_the_live_folder(self) -> None:
        with TemporaryDirectory() as d, unittest.mock.patch.dict(os.environ, {"CS2COACH_SERVER_HOME": d}):
            self.assertEqual(F.past_rows(), [])   # no file yet
            f = serverdrills.folder("flow") / "results.jsonl"
            f.parent.mkdir(parents=True)
            f.write_text('{"stop": 1, "streak": 1}\nnot json\n[1]\n{"event": "complete"}\n')
            self.assertEqual(F.past_rows(), [{"stop": 1, "streak": 1}, {"event": "complete"}])


class StandingTest(unittest.TestCase):
    def test_old_rows_are_normal_and_bests_go_per_level(self) -> None:
        self.assertEqual(F.standing([]), (0, [0, 0, 0]))
        old = [stop("clean", 1), stop("clean", 2), stop("slow", 0, 240)]
        self.assertEqual(F.standing(old), (0, [2, 0, 0]))
        rs = old + [{"event": "level", "level": 1}, at(1, "clean", 1), at(1, "clean", 2), at(1, "clean", 3),
                    {"event": "complete"}]
        self.assertEqual(F.standing(rs), (1, [2, 3, 0]))

    def test_a_level_up_on_his_last_stop_starts_him_there(self) -> None:
        self.assertEqual(F.standing([at(1, "clean", 4), {"event": "level", "level": 2}, {"event": "complete"}]),
                         (2, [0, 4, 0]))

    def test_odd_levels_are_clamped(self) -> None:
        self.assertEqual([F.level_of(r) for r in ({"level": 7}, {"level": -1}, {"level": "x"}, {})], [2, 0, 0, 0])

    def test_session_takes_his_past_unless_given(self) -> None:
        rs = [at(0, "clean", 5), {"event": "level", "level": 1, "t": 1.0}, at(1, "clean", 2)]
        with unittest.mock.patch.object(F, "past_rows", return_value=rs):
            s = F.session("de_dust2")
            self.assertEqual((s["level"], s["bests"], s["up"]), (1, [5, 2, 0], F.UP_STOPS))
            self.assertEqual(F.session("de_dust2", level=0)["bests"], [5, 2, 0])
            self.assertEqual(F.session("de_dust2", bests=[1, 1, 1])["level"], 1)
        with unittest.mock.patch.object(F, "past_rows", side_effect=AssertionError("read")):
            s = F.session("de_dust2", level=2, bests=(0, 0, 9), up=2)
        self.assertEqual((s["level"], s["bests"], s["up"]), (2, [0, 0, 9], 2))


class ScoreLevelsTest(unittest.TestCase):
    def test_clean_pct_on_the_150_ms_standard(self) -> None:
        rs = [at(1, "clean", 1), at(1, "slow", 0, 140), at(1, "slow", 0, 151), at(0, "slow", 0, 240),
              at(1, "late", 0, None), {"t": 200.0, "event": "complete"}]
        g = F.score(rs)
        self.assertEqual((g["clean"], g["clean_pct"]), (2, 40.0))
        self.assertTrue(F.standard({"result": "slow", "stop_ms": 150.0}))
        self.assertFalse(F.standard({"result": "slow", "stop_ms": None}))

    def test_top_level_and_bests_per_level_a_level_up_starts_the_run_over(self) -> None:
        rs = [at(0, "clean", 1), at(0, "clean", 2), {"t": 100.0, "event": "level", "level": 1},
              at(1, "clean", 1), at(1, "slow", 0, 240), at(1, "clean", 1), at(1, "clean", 2), at(1, "clean", 3),
              {"t": 100.0, "event": "level", "level": 2}]
        g = F.score(rs)
        self.assertEqual((g["best_streak"], g["bests"], g["level"]), (3, {"normal": 2, "fast": 3}, 2))
        self.assertEqual(F.score([stop("clean", 1)])["level"], 0)
        self.assertEqual(F.score([])["bests"], {})

    def test_a_level_up_outside_his_windows_is_not_his(self) -> None:
        rs = [at(0, "clean", 1), {"t": 900.0, "event": "level", "level": 1}]
        self.assertEqual(F.score(rs, [(90.0, 110.0)])["level"], 0)


class LevelChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in F.test_checks(rs) if not ok]

    def test_the_self_test_must_climb_each_level_in_turn(self) -> None:
        good = played()
        self.assertEqual(self.failed(good), [])
        no_chain = self.failed(named([r for r in good if r["level"] < 2]))
        self.assertEqual(no_chain, ["80 % clean took him up to fast, then chain",
                                    "chain cues came straight after the stop, no rest",
                                    *[n for n, _ in A.test_checks([])][:2],  # its turn was in chain
                                    *[n for n, _ in S.test_checks([])]])  # its synced count has a gap
        self.assertIn("80 % clean took him up to fast, then chain", self.failed(good[::-1]))

    def test_streak_best_and_rest_per_level(self) -> None:
        good = played()
        kept_up = [{**r, "streak": 3} if i == 3 else r for i, r in enumerate(good)]
        self.assertIn("his streak started over at each level up", self.failed(kept_up))
        self.assertEqual(self.failed([{**r, "level_best": 0} if i == 1 else r for i, r in enumerate(good)]),
                         ["his best streak was kept per level"])
        rested = [{**r, "gap_ms": 700} if r["level"] == 2 else r for r in good]
        self.assertEqual(self.failed(rested), ["chain cues came straight after the stop, no rest"])
        chains = [i for i, r in enumerate(good) if r["level"] == 2]
        self.assertEqual(self.failed([{**r, "gap_ms": None} if i == chains[0] else r for i, r in enumerate(good)]), [])  # after a !skip
        self.assertIn("chain cues came straight after the stop, no rest",
                      self.failed([{**r, "gap_ms": None} if i in chains[:2] else r for i, r in enumerate(good)]))
        rushed = [{**r, "gap_ms": 16} if r["level"] == 1 else r for r in good]
        self.assertEqual(self.failed(rushed), ["normal and fast cues kept their rest"])
        self.assertIn("his streak started over at each level up", self.failed([{**r, "level": 0} for r in good]))


if __name__ == "__main__":
    unittest.main()
