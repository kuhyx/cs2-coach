"""coach.strafeflowprompt: after 2 let-gos in a row the key to tap (review 1797611987)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowprompt as P
from tests.test_strafeflow import own, played, stop


def row(result: str, short: int = 0, sync: bool = True, **kw: object) -> dict:
    return {**stop(result, 0), "pace": "self", "short": short, "in_sync": sync, **kw}


class ExpectedTest(unittest.TestCase):
    def test_two_let_gos_in_a_row_prompt_three_runs(self) -> None:
        rs = [row(r) for r in ("let_go", "let_go", "slow", "slow", "slow", "slow")]
        self.assertEqual(P.expected(rs), [False, False, True, True, True, False])

    def test_one_let_go_or_a_clean_stop_at_speed_does_not_or_ends_it(self) -> None:
        self.assertEqual(P.expected([row(r) for r in ("let_go", "clean", "let_go", "slow")]), [False] * 4)
        rs = [row(r) for r in ("let_go", "let_go", "clean", "slow")]
        self.assertEqual(P.expected(rs), [False, False, True, False])
        out = [row(r, sync=False) for r in ("let_go", "let_go", "clean", "clean", "clean")]
        self.assertEqual(P.expected(out), [False, False, True, True, True])  # a clean stop out of sync keeps it

    def test_another_let_go_starts_the_count_over_and_short_runs_count(self) -> None:
        rs = [row(r) for r in ("let_go", "let_go", "let_go", "slow", "slow", "slow", "slow")]
        self.assertEqual(P.expected(rs), [False, False, True, True, True, True, False])
        shorts = [row("let_go"), row("let_go"), row("slow", 1), row("slow", 3), row("slow", 3)]
        self.assertEqual(P.expected(shorts), [False, False, True, False, False])


class ScoreTest(unittest.TestCase):
    def test_prompted_stops_apart_from_the_rest(self) -> None:
        rs = [row("let_go"), row("let_go"), row("let_go", prompted=True), row("clean", prompted=True),
              row("slow"), {**stop("clean", 1)}]
        g = F.score(rs)
        self.assertEqual((g["prompted"], g["prompted_clean"], g["prompted_let_go"], g["unprompted_let_go"]), (2, 1, 1, 2))
        self.assertEqual(F.score([])["prompted"], 0)


class ChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in P.test_checks(rs) if not ok]

    def test_the_self_test_prompts_after_its_two_let_gos(self) -> None:
        good = own()
        self.assertEqual(self.failed(good), [])
        self.assertEqual(self.failed(played()), [])
        came = "prompt: it came after 2 let-gos in a row and ended on a clean stop at speed"
        named = "prompt: the big text named the counter key of the run, not the streak"
        none = "prompt: no other stop showed a key"
        self.assertEqual(self.failed([{**r, "prompted": False} for r in good]), [came, named, none])
        self.assertEqual(self.failed([{**r, "prompted": True} if r["stop"] == 17 else r for r in good]), [came, named])
        self.assertEqual(self.failed([{**r, "prompted": False} if r["stop"] == 16 else r for r in good]), [came, named, none])
        self.assertEqual(self.failed([{**r, "tap_key": "A"} if r["prompted"] else r for r in good]), [named])
        self.assertEqual(self.failed([{**r, "prompt_big": "4 #ffffff"} if r["prompted"] else r for r in good]), [named])
        self.assertEqual(self.failed([{**r, "prompt_big": "TAP D #ffa500"} if r["stop"] == 14 else r for r in good]), [none])
        self.assertEqual(self.failed([]), [came, named, none])


if __name__ == "__main__":
    unittest.main()
