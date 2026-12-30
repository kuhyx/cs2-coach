"""coach.strafeflowprompt: after 2 let-gos in a row the key to tap (review 1797611987), after 3 late
taps in a row the roll (review 1797772732)."""
from __future__ import annotations

import unittest

from coach import strafeflow as F
from coach import strafeflowprompt as P
from tests.test_strafeflow import own, played, stop

L, R = "let_go", "late"


def row(result: str, short: int = 0, sync: bool = True, **kw: object) -> dict:
    return {**stop(result, 0), "pace": "self", "short": short, "in_sync": sync, **kw}


class ExpectedTest(unittest.TestCase):
    def test_two_let_gos_in_a_row_prompt_three_runs(self) -> None:
        rs = [row(r) for r in ("let_go", "let_go", "slow", "slow", "slow", "slow")]
        self.assertEqual(P.expected(rs), [None, None, L, L, L, None])

    def test_one_let_go_or_a_clean_stop_at_speed_does_not_or_ends_it(self) -> None:
        self.assertEqual(P.expected([row(r) for r in ("let_go", "clean", "let_go", "slow")]), [None] * 4)
        rs = [row(r) for r in ("let_go", "let_go", "clean", "slow")]
        self.assertEqual(P.expected(rs), [None, None, L, None])
        out = [row(r, sync=False) for r in ("let_go", "let_go", "clean", "clean", "clean")]
        self.assertEqual(P.expected(out), [None, None, L, L, L])  # a clean stop out of sync keeps it
        rolled = [row("let_go"), row("let_go"), row("slow", gap_ms=0), row("slow")]
        self.assertEqual(P.expected(rolled), [None, None, L, L])  # a roll does not end the key

    def test_another_let_go_starts_the_count_over_and_short_runs_count(self) -> None:
        rs = [row(r) for r in ("let_go", "let_go", "let_go", "slow", "slow", "slow", "slow")]
        self.assertEqual(P.expected(rs), [None, None, L, L, L, L, None])
        shorts = [row("let_go"), row("let_go"), row("slow", 1), row("slow", 3), row("slow", 3)]
        self.assertEqual(P.expected(shorts), [None, None, L, None, None])

    def test_three_late_taps_in_a_row_prompt_the_roll_and_a_roll_ends_it(self) -> None:
        late = [row("late_tap", gap_ms=94) for _ in range(3)]
        self.assertEqual(P.expected([*late, *(row("slow", gap_ms=60) for _ in range(4))]), [None] * 3 + [R] * 3 + [None])
        self.assertEqual(P.expected([*late[:2], row("clean", gap_ms=0), late[0], row("slow")]), [None] * 5)
        self.assertEqual(P.expected([*late, row("slow", gap_ms=30), row("slow")]), [None] * 3 + [R, None])
        self.assertEqual(P.expected([*late, row("clean", gap_ms=60), row("slow")]), [None] * 3 + [R, R])  # clean, not a roll
        self.assertEqual(P.expected([*late, row("let_go"), row("let_go"), row("slow")]), [None] * 3 + [R, R, L])
        self.assertEqual(P.expected([*late, late[0], row("slow"), row("slow"), row("slow")]), [None] * 3 + [R] * 4)

    def test_the_big_text(self) -> None:
        self.assertEqual(P.big({"tap_key": "D", "prompt_kind": L}), "TAP D #ffa500")
        self.assertEqual(P.big({"tap_key": "D", "prompt_kind": R}), "D DOWN, THEN LIFT A #ffa500")
        self.assertEqual(P.big({"tap_key": "A", "prompt_kind": R}), "A DOWN, THEN LIFT D #ffa500")


class RestTest(unittest.TestCase):
    def test_after_a_late_tap_on_an_a_run_the_pause_keeps_the_a_runs_keys(self) -> None:
        prev, on = row("late_tap", dir="A"), row("slow", dir="D", prompted=True, prompt_kind=R)
        self.assertEqual(P.coming(prev, on), "A")
        self.assertEqual(P.rest(prev, on), "D DOWN, THEN LIFT A #ffa500")
        self.assertEqual(P.rest(prev, {**on, "prompt_kind": L}), "TAP D #ffa500")

    def test_the_lead_side_while_the_lead_is_on_and_nothing_without_a_prompt_or_a_side(self) -> None:
        prev, on = row("late_tap", dir="A"), row("slow", dir="D", prompted=True, prompt_kind=R, lead=True)
        self.assertEqual(P.rest(prev, on), "A DOWN, THEN LIFT D #ffa500")
        self.assertIsNone(P.rest(prev, {**on, "prompted": False}))
        self.assertIsNone(P.rest(None, {**on, "lead": False}))


class ScoreTest(unittest.TestCase):
    def test_prompted_stops_apart_from_the_rest(self) -> None:
        rs = [row("let_go"), row("let_go"), row("let_go", prompted=True), row("clean", prompted=True, gap_ms=10),
              row("slow", gap_ms=94), {**stop("clean", 1)}]
        g = F.score(rs)
        self.assertEqual((g["prompted"], g["prompted_clean"], g["prompted_let_go"], g["unprompted_let_go"]), (2, 1, 1, 2))
        self.assertEqual((g["prompted_gap_ms"], g["unprompted_gap_ms"]), (10, 94))
        self.assertEqual(F.score([])["prompted"], 0)
        self.assertEqual(F.score([])["prompted_gap_ms"], None)

    def test_late_taps_and_gaps_prompted_or_not(self) -> None:
        rs = [*(row("late_tap", gap_ms=g) for g in (78, 109, 94)), row("late_tap", prompted=True, gap_ms=61),
              row("clean", prompted=True, gap_ms=0), row("let_go")]
        g = F.score(rs)
        self.assertEqual((g["prompted_late_tap"], g["unprompted_late_tap"]), (1, 3))
        self.assertEqual((g["prompted_gap_ms"], g["unprompted_gap_ms"]), (30, 94))


class ChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in P.test_checks(rs) if not ok]

    def test_the_self_test_prompts_after_its_two_let_gos_and_its_three_late_taps(self) -> None:
        good = own()
        self.assertEqual(self.failed(good), [])
        self.assertEqual(self.failed(played()), [])
        came = "prompt: it came after 2 let-gos in a row and ended on a clean stop at speed"
        late = "prompt: 3 late taps in a row brought the roll, and a rolled stop ended it"
        named = "prompt: the big text named the counter key of the run, not the streak"
        none = "prompt: no other stop showed a key"
        kept = "prompt: in the pause it kept the keys of the last judged run's side (the lead's)"
        flipped = [{**r, "prompt_rest": r["prompt_big"]} for r in good]  # the key he had just tapped
        self.assertEqual(self.failed(flipped), [kept])
        self.assertEqual(self.failed([{**r, "prompted": False} for r in good]), [came, late, named, kept, none])
        self.assertEqual(self.failed([{**r, "prompted": True} if r["stop"] == 17 else r for r in good]), [came, late, named, kept])
        self.assertEqual(self.failed([{**r, "prompted": False} if r["stop"] == 16 else r for r in good]), [came, late, kept, none])
        self.assertEqual(self.failed([{**r, "tap_key": "A"} if r["prompted"] else r for r in good]), [named])
        self.assertEqual(self.failed([{**r, "prompt_big": "4 #ffffff"} if r["prompted"] else r for r in good]), [named])
        self.assertEqual(self.failed([{**r, "prompt_big": "TAP D #ffa500"} if r["stop"] == 14 else r for r in good]), [none])
        self.assertEqual(self.failed([{**r, "prompt_kind": L} if r["stop"] == 21 else r for r in good]), [came, late, named, kept])
        self.assertEqual(self.failed([{**r, "gap_ms": 60} if r["stop"] == 21 else r for r in good]), [came, late])
        self.assertEqual(self.failed([{**r, "prompt_kind": R} if r["stop"] == 18 else r for r in good]), [came, late, none])
        self.assertEqual(self.failed([]), [came, late, named, kept, none])


if __name__ == "__main__":
    unittest.main()
