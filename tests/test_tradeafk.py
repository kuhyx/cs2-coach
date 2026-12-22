"""coach.tradeafk: a rep he was away from ends afk, counts nowhere; the self-test's staged pause."""
from __future__ import annotations

import unittest

from coach import tradeafk as A
from coach import tradedrill as T
from coach import tradevoid as V


def row(result: str, spot: int = 1, run: int = 1, **kw: object) -> dict:
    return {"t": 100.0, "result": result, "traded": result == "traded", "spot": spot, "run": run, "secs": 1.0,
            "stage": 1, "cue_s": 1.5, "killer_hp_end": None if result == "traded" else 100} | kw


def afk(spot: int = 2, run: int = 2, **kw: object) -> dict:
    return row(A.AFK, spot, run, why="idle", phase="wait", idle_s=8.0) | kw


class ScoreTest(unittest.TestCase):
    def test_afk_reps_count_nowhere(self) -> None:
        rs = [row("traded")] * 5 + [row("lost")] * 5 + [afk()] * 2 + [row(V.VOID, killer_hp_end=None)]
        g = T.score(rs)
        self.assertEqual((g["reps"], g["traded_pct"], g["afk"], g["void"]), (10, 50.0, 2, 1))
        self.assertNotIn(A.AFK, g["results"])
        self.assertEqual(V.counted(rs), rs[:10])
        self.assertEqual(A.away(rs), 2)


class AfkOkTest(unittest.TestCase):
    def rows(self, *mid: dict) -> list[dict]:
        return [row("lost"), {"event": "late_kill"}, row("missed_unseen", 2), row(V.VOID, 2, 2), row("lost", 2, 2),
                row("traded", 2, 3), *mid]

    def back(self, **kw: object) -> dict:
        return row("traded", 2, 2, afk_s=9.4) | kw

    def test_the_staged_pause_and_its_rep_again(self) -> None:
        self.assertTrue(A.afk_ok(self.rows(afk(), self.back())))
        self.assertEqual(A.checks(self.rows(afk(), self.back()))[0], (A.CHECK, True))

    def test_a_wrong_pause(self) -> None:
        self.assertFalse(A.afk_ok(self.rows()))                                    # none
        self.assertFalse(A.afk_ok(self.rows(afk())))                               # nothing after it
        self.assertFalse(A.afk_ok(self.rows(afk(), afk(), self.back())))           # two
        self.assertFalse(A.afk_ok([row("lost"), afk(), self.back()]))              # not the staged rep
        self.assertFalse(A.afk_ok(self.rows(afk(why="scoreboard"), self.back())))  # not the idle one
        self.assertFalse(A.afk_ok(self.rows(afk(phase="live"), self.back())))
        self.assertFalse(A.afk_ok(self.rows(afk(traded=True), self.back())))
        self.assertFalse(A.afk_ok(self.rows(afk(idle_s=7.0), self.back())))       # too soon
        self.assertFalse(A.afk_ok(self.rows(afk(), self.back(spot=3))))            # the next spot, not again
        self.assertFalse(A.afk_ok(self.rows(afk(), self.back(afk_s=None))))        # afk_s not logged
        self.assertFalse(A.afk_ok(self.rows(afk(), self.back(afk_s=7.0))))
        self.assertFalse(A.afk_ok(self.rows(afk(), self.back(cue_s=4.0))))         # its cue not 1.5 s after him
        self.assertFalse(A.afk_ok(self.rows(afk(), self.back(), row("lost", 3, afk_s=2.5))))  # afk_s on another row


if __name__ == "__main__":
    unittest.main()
