"""coach.strafeflow: stops timed from his counter-key press, not the STOP cue (review 1797522918)."""
from __future__ import annotations

import unittest

from coach import serverdrills
from coach import strafeflow as F
from tests.test_strafeflow import played, stop


def keyed(result: str, react: int | None, decel: int | None, keys: bool = True, ms: int | None = 400) -> dict:
    return {**stop(result, 0, ms), "react_ms": react, "decel_ms": decel, "counter": result != "let_go", "keys": keys}


class StandardTest(unittest.TestCase):
    def test_a_slow_stop_counts_on_its_decel_from_the_tap(self) -> None:
        self.assertTrue(F.standard(keyed("slow", 260, 140)))    # fast level's 0.12 s missed, 0.15 s kept
        self.assertFalse(F.standard(keyed("slow", 260, 151)))
        self.assertFalse(F.standard(keyed("slow", 260, None, ms=100)))  # the cue's ms no longer counts
        self.assertFalse(F.standard(keyed("let_go", 260, 90)))  # no counter press: never clean
        self.assertTrue(F.standard(keyed("clean", 260, 16)))

    def test_buttons_unread_from_the_cue_with_his_reaction(self) -> None:
        self.assertTrue(F.standard(keyed("slow", None, None, keys=False, ms=F.STANDARD_MS + F.REACT_MS)))
        self.assertFalse(F.standard(keyed("slow", None, None, keys=False, ms=451)))

    def test_rows_from_before_the_keys_keep_the_cue(self) -> None:
        self.assertTrue(F.standard(stop("slow", 0, 150)))
        self.assertFalse(F.standard(stop("slow", 0, 288)))


class ScoreTest(unittest.TestCase):
    def test_reaction_and_decel_medians_apart(self) -> None:
        rs = [keyed("clean", 250, 20, ms=270), keyed("clean", 300, 40, ms=340), keyed("let_go", 280, 230, ms=510),
              stop("late", 0, None)]
        g = F.score(rs)
        self.assertEqual((g["react_ms"], g["decel_ms"], g["stop_ms"]), (280, 40, 340))
        self.assertEqual(g["results"], {"clean": 2, "let_go": 1, "late": 1})
        self.assertIsNone(F.score([stop("clean", 1)])["react_ms"])


class SelfTestTest(unittest.TestCase):
    def fails(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in F.test_checks(rs) if not ok]

    def test_a_human_reaction_still_cleans_on_the_tap(self) -> None:
        name = "a counter tap after a human reaction was clean, timed from the tap"
        good = played()
        self.assertEqual(self.fails(good), [])
        instant = [{**r, "react_ms": 0} for r in good]  # the old bot: no reaction at all
        self.assertEqual(self.fails(instant), [name])
        slow = [{**r, "decel_ms": 200} for r in good]
        self.assertEqual(self.fails(slow), [name])
        bare = [{k: v for k, v in r.items() if k not in ("react_ms", "decel_ms")} for r in good]
        self.assertEqual(self.fails(bare), [name])

    def test_keys_read_at_every_stop(self) -> None:
        good = played()
        self.assertEqual(self.fails([*good[:-1], {**good[-1], "keys": False}]), ["his A/D keys were read at every stop"])
        self.assertIn("his A/D keys were read at every stop", self.fails([]))

    def test_e2e_prints_react_and_decel(self) -> None:
        sd = serverdrills.get("flow")
        assert sd is not None and sd.selftest is not None
        self.assertIn("react_ms", F.TEST_FIELDS)
        self.assertIn("decel_ms", F.TEST_FIELDS)
        self.assertIn("let_go", F.RESULTS)


if __name__ == "__main__":
    unittest.main()
