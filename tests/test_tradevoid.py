"""coach.tradevoid: a rep whose killer died by another hand counts nowhere; the self-test's staged void."""
from __future__ import annotations

import unittest

from coach import tradedrill as T
from coach import tradevoid as V


def row(result: str, spot: int = 1, run: int = 1, **kw: object) -> dict:
    return {"t": 100.0, "result": result, "traded": result == "traded", "spot": spot, "run": run, "secs": 1.0,
            "stage": 1, "killer_hp_end": None if result in ("traded", V.VOID) else 100} | kw


def void(spot: int = 2, run: int = 2, by: object = "world") -> dict:
    return row(V.VOID, spot, run, killer_died_by={"by": by, "weapon": "world", "s": 1.2})


class ScoreTest(unittest.TestCase):
    def test_void_reps_count_nowhere(self) -> None:
        rs = [row("traded")] * 5 + [row("lost")] * 5 + [void()] * 3 + [row("afk")]
        g = T.score(rs)
        self.assertEqual((g["reps"], g["full_reps"], g["traded_pct"], g["void"]), (10, 10, 50.0, 3))
        self.assertNotIn(V.VOID, g["results"])
        self.assertEqual(V.counted(rs), rs[:10])


class VoidOkTest(unittest.TestCase):
    def rows(self, *mid: dict) -> list[dict]:
        return [row("lost"), {"event": "late_kill"}, row("missed_unseen", 2), row("lost", 2, 2), *mid]

    def test_the_staged_void_and_its_spot_again(self) -> None:
        self.assertTrue(V.void_ok(self.rows(void(), row("traded", 2, 2))))
        self.assertTrue(V.void_ok(self.rows(row("afk", 2, 2), void(), row("traded", 2, 2))))  # an afk rep not counted

    def test_a_wrong_void(self) -> None:
        self.assertFalse(V.void_ok(self.rows()))                                   # none
        self.assertFalse(V.void_ok(self.rows(void())))                             # nothing after it
        self.assertFalse(V.void_ok(self.rows(void(), void(), row("traded", 2, 2))))  # two
        self.assertFalse(V.void_ok(self.rows(void(), row("traded", 3, 1))))        # the next spot, not again
        self.assertFalse(V.void_ok(self.rows(void(by="unknown"), row("traded", 2, 2))))  # its death unseen
        self.assertFalse(V.void_ok(self.rows(void() | {"killer_died_by": None}, row("traded", 2, 2))))
        self.assertFalse(V.void_ok(self.rows(void() | {"killer_hp_end": 0}, row("traded", 2, 2))))
        self.assertFalse(V.void_ok([row("lost"), void(1, 1), row("lost")]))         # not the staged rep


if __name__ == "__main__":
    unittest.main()
