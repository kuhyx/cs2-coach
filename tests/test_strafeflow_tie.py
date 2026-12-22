"""coach.strafeflowside's tie-break: when the tap % rule picks no side, the let-gos, then the gap, name
the side to start on (review 1797772732)."""
from __future__ import annotations

import unittest
import unittest.mock

from coach import strafeflow as F
from coach import strafeflowside as S
from tests.test_strafeflow import own
from tests.test_strafeflow_side import END, run


def gaps(side: str, *ms: int) -> list[dict]:
    """Self late taps on `side` with these gaps."""
    return [{**r, "pace": "self", "gap_ms": m} for r, m in zip(run(side, "late_tap", len(ms)), ms)]


REVIEW = run("A", "let_go", 2) + run("A", "late_tap", 17) + run("D", "late_tap", 21) + [END]


class TieTest(unittest.TestCase):
    def test_the_review_s_let_gos_name_the_a_runs(self) -> None:
        """Review 1797772732: tap % 0 on both sides; both let-gos were A runs, 2 of 19, 0 of 21 on D."""
        g = F.score(REVIEW)
        self.assertEqual((g["sides"]["A"]["tap_pct"], g["sides"]["D"]["tap_pct"]), (0.0, 0.0))
        self.assertEqual(S.lead(g), ("A", "let_go"))
        self.assertEqual(S.said(g), "A runs: 2 let-gos, D runs: 0, start on A")
        self.assertTrue(S.line(g).endswith("; A runs: 2 let-gos, D runs: 0, start on A"))
        self.assertEqual(S.lead_for(REVIEW, F.score), ("A", S.TIE_STOPS))

    def test_one_let_go_and_the_mirror(self) -> None:
        g = F.score(run("A", "late_tap", 10) + run("D", "let_go", 1) + run("D", "late_tap", 9) + [END])
        self.assertEqual(S.said(g), "D runs: 1 let-go, A runs: 0, start on D")

    def test_the_longer_median_gap_when_the_let_gos_tie(self) -> None:
        g = F.score(gaps("A", 60, 61, 70, 80, 90, 100, 110, 120) + gaps("D", -5, 0, 10, 20, 30, 40, 50, 63) + [END])
        self.assertEqual((g["sides"]["A"]["gap_ms"], g["sides"]["D"]["gap_ms"]), (85, 25))
        self.assertEqual(S.lead(g), ("A", "gap"))
        self.assertEqual(S.said(g), "A runs: gap 85 ms, D runs: 25 ms, start on A")
        g = F.score(gaps("A", 10, 10, 10, 10, 10, 10, 10, 11) + gaps("D", 30, 30, 30, 30, 30, 30, 30, 30) + [END])
        self.assertEqual(S.said(g), "D runs: gap 30 ms, A runs: 10 ms, start on D")

    def test_no_side_on_a_full_tie_or_without_gaps(self) -> None:
        self.assertIsNone(S.lead(F.score(gaps("A", *[40] * 8) + gaps("D", *[40] * 8) + [END])))
        self.assertIsNone(S.said(F.score(run("A", "late_tap", 8) + run("D", "late_tap", 8) + [END])))
        self.assertEqual(S.lead_for(run("A", "late_tap", 8) + run("D", "late_tap", 8) + [END], F.score), (None, S.LEAD_STOPS))

    def test_the_tap_rule_still_comes_first(self) -> None:
        rs = run("A", "clean", 5) + run("A", "late_tap", 5) + run("D", "clean", 7) + run("D", "let_go", 3) + [END]
        self.assertEqual(S.lead(F.score(rs)), ("A", "tap"))
        self.assertEqual(S.said(F.score(rs)), "A runs: 5 of 10 tapped, D runs: 7 of 10, start on A")

    def test_a_tie_break_leads_the_next_session_for_5_stops(self) -> None:
        with unittest.mock.patch.object(F, "past_rows", return_value=REVIEW):
            s = F.session("de_dust2")
        self.assertEqual((s["lead_side"], s["lead_stops"]), ("A", 5))


class NamedTest(unittest.TestCase):
    def test_each_self_row_names_the_coach_s_side(self) -> None:
        from tests.test_strafeflow import played
        rs = [r for r in played() if "result" in r]
        self.assertTrue(all(S.nexts(rs, r) for r in rs if r.get("pace") == "self"))
        i = max(i for i, r in enumerate(rs) if r.get("pace") == "self")
        self.assertEqual(rs[i]["lead_next"], "D")
        bad = rs[:i] + [{**rs[i], "lead_next": "A"}]
        self.assertFalse(S.nexts(bad, bad[i]))
        self.assertEqual([n for n, ok in S.test_checks(own()) if not ok], [])
