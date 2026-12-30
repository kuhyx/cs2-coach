"""coach.strafeflowside: each run side scored apart, the weak side first (review 1797611987)."""
from __future__ import annotations

import unittest
import unittest.mock

from coach import strafeflow as F
from coach import strafeflowside as S
from tests.test_strafeflow import own, stop


def run(side: str, result: str, n: int = 1, session: str = "s1") -> list[dict]:
    return [{**stop(result, 0), "dir": side, "session": session, "in_sync": True} for _ in range(n)]


END = {"t": 900.0, "event": "complete", "stops": 6, "session": "s1"}


class SidesTest(unittest.TestCase):
    def test_taps_let_gos_and_late_taps_per_run_side(self) -> None:
        """Review 1797611987: runs on A were let-gos 22 of 53 (41.5 %), runs on D 17 of 54 (31.5 %)."""
        rs = run("A", "let_go", 22) + run("A", "clean", 29) + run("A", "late_tap", 2) \
            + run("D", "let_go", 17) + run("D", "clean", 35) + run("D", "late_tap", 2) + [END]
        a, d = F.score(rs)["sides"]["A"], F.score(rs)["sides"]["D"]
        self.assertEqual((a["synced"], a["let_go_pct"], a["tap_pct"], a["late_tap_pct"]), (53, 41.5, 54.7, 3.8))
        self.assertEqual((d["synced"], d["let_go_pct"], d["tap_pct"], d["late_tap_pct"]), (54, 31.5, 64.8, 3.7))
        self.assertEqual(S.lead_side(F.score(rs)), "A")

    def test_a_side_with_no_synced_stop_is_none_and_a_short_session_has_no_pct(self) -> None:
        g = F.score(run("D", "clean", 2) + [{**stop("clean", 1), "dir": "A", "in_sync": False}])
        self.assertEqual(g["sides"], {"A": None, "D": {"synced": 2, "tap_pct": None, "let_go_pct": None, "late_tap_pct": None,
                                                     "taps": 2, "let_gos": 0, "gap_ms": None,
                                                     "switched": 0, "switched_pct": None}})
        self.assertIsNone(S.line(g))
        self.assertEqual(F.score([])["sides"], {"A": None, "D": None})

    def test_the_report_line(self) -> None:
        g = F.score(run("A", "let_go", 4) + run("A", "clean", 6) + run("D", "clean", 10) + [END])
        self.assertEqual(S.line(g), "A runs 60.0 % taps, 40.0 % let go, 0.0 % late (10 stops); "
                                    "D runs 100.0 % taps, 0.0 % let go, 0.0 % late (10 stops), after a switch 100.0 % clean (1); "
                                    "A runs: 6 of 10 tapped, D runs: 10 of 10, start on A")


class LeadSideTest(unittest.TestCase):
    def score(self, a: int, d: int, n: int = 10) -> dict:
        """a, d: clean stops of n on A and D."""
        rs = run("A", "clean", a) + run("A", "let_go", n - a) + run("D", "clean", d) + run("D", "let_go", n - d)
        return F.score(rs + [END])

    def test_a_side_ten_points_worse_leads_the_next_session(self) -> None:
        self.assertEqual(S.lead_side(self.score(5, 6)), "A")
        self.assertEqual(S.lead_side(self.score(7, 5)), "D")
        self.assertIsNone(S.lead_side(self.score(5, 5)))
        self.assertEqual(S.lead_side(self.score(9, 10)), "A")   # exactly 10 points
        self.assertEqual(S.lead_side(self.score(10, 9, n=20)), "D")  # 5 points: D's 11 let-gos to A's 10

    def test_no_lead_without_both_sides_or_enough_stops(self) -> None:
        self.assertIsNone(S.lead_side({}))
        self.assertIsNone(S.lead_side(F.score(run("A", "clean", 12) + [END])))
        self.assertIsNone(S.lead_side(self.score(1, 5, n=S.SIDE_MIN - 1)))
        self.assertIsNone(S.lead_side({"sides": {"A": {"synced": 9, "tap_pct": None}, "D": {"synced": 9, "tap_pct": 50.0}}}))

    def test_the_last_session_decides(self) -> None:
        old = run("A", "clean", 9, "s0") + run("A", "let_go", 1, "s0") + run("D", "let_go", 10, "s0") + [{**END, "session": "s0"}]
        new = run("A", "let_go", 10, "s1") + run("D", "clean", 10, "s1") + [END]
        self.assertEqual(S.last_rows(old + new), new)
        self.assertEqual(S.last_rows([{"session": "s1", "event": "ready"}]), [])
        self.assertEqual(S.last_rows([]), [])
        self.assertEqual(S.lead_for(old + new, F.score), ("A", S.LEAD_STOPS))
        self.assertEqual(S.lead_for(old, F.score), ("D", S.LEAD_STOPS))
        self.assertEqual(S.lead_for([], F.score), (None, S.LEAD_STOPS))

    def test_session_json_gets_the_side_at_his_own_pace(self) -> None:
        rows = run("A", "let_go", 10) + run("D", "clean", 10) + [END]
        with unittest.mock.patch.object(F, "past_rows", return_value=rows):
            s = F.session("de_dust2")
            cued = F.session("de_dust2", pace="cue", self_after=18)
            given = F.session("de_dust2", lead="D", lead_stops=19)
        self.assertEqual((s["lead_side"], s["lead_stops"]), ("A", S.LEAD_STOPS))
        self.assertNotIn("lead_side", cued)
        self.assertEqual((given["lead_side"], given["lead_stops"]), ("D", 19))
        with unittest.mock.patch.object(F, "past_rows", return_value=[]):
            self.assertNotIn("lead_side", F.session("de_dust2"))
        self.assertNotIn("lead_side", F.session("de_dust2", level=0, bests=[0, 0, 0]))

    def test_the_hud_words(self) -> None:
        self.assertEqual(S.text("A"), "LEFT RUNS ONLY: stop with D")
        self.assertEqual(S.text("D"), "RIGHT RUNS ONLY: stop with A")


class SelfTestChecksTest(unittest.TestCase):
    def failed(self, rs: list[dict]) -> list[str]:
        return [name for name, ok in S.test_checks(rs) if not ok]

    def test_the_bot_s_lead(self) -> None:
        self.assertEqual(self.failed(own()), [])
        self.assertEqual(len(self.failed([])), 5)
        wrong = [{**r, "lead_skipped": 0} for r in own()]
        self.assertEqual(len(self.failed(wrong)), 1)
        both = [{**r, "lead": True} for r in own()]
        self.assertEqual(len(self.failed(both)), 2)
        other = [{**r, "dir": "A"} for r in own()]
        self.assertEqual(len(self.failed(other)), 1)
        same = [{**r, "switched": False} for r in own()]
        self.assertEqual(self.failed(same), ["after the lead every judged stop switched sides"])
        silent = [{**r, "now_big": None} for r in own()]
        self.assertEqual(self.failed(silent), ["a run from the same side was not judged, NOW and the side due on screen"])


class SwitchedTest(unittest.TestCase):
    def test_a_session_from_before_is_told_from_its_dirs(self) -> None:
        """An unsynced stop is still the last judged one; no wrong_side count, so no words about it."""
        rs = run("A", "clean", 4) + run("D", "let_go") + [{**stop("clean", 1), "dir": "A", "in_sync": False}] \
            + run("D", "clean", 4) + [END]
        g = F.score(rs)
        self.assertEqual((g["sides"]["D"]["switched"], g["sides"]["D"]["switched_pct"]), (2, 50.0))
        self.assertEqual((g["sides"]["A"]["switched"], g["sides"]["A"]["switched_pct"]), (0, None))
        self.assertIsNone(g["wrong_side"])
        self.assertNotIn("wrong side", str(S.line(g)))

    def test_the_rows_own_words_come_first(self) -> None:
        rs = [{**r, "switched": True, "wrong_side": i} for i, r in enumerate(run("A", "clean", 3))]
        self.assertEqual(S.switched(rs), rs)
        g = F.score(rs + [END])
        self.assertEqual((g["sides"]["A"]["switched"], g["wrong_side"]), (3, 2))
        self.assertIn("2 runs from the wrong side not judged", str(S.line(g)))


class ReviewTest(unittest.TestCase):
    def test_the_review_lists_each_side_of_the_last_flow_sessions(self) -> None:
        from coach import review
        rows = run("A", "let_go", 4) + run("A", "clean", 6) + run("D", "clean", 10) + [END]
        facts, _ = review.drill({"id": "flow", "name": "Flow"}, [{"date": "2026-12-19", "rows": rows}, {"date": "2026-12-20"}], [])
        self.assertIn("2026-12-19: " + str(S.line(F.score(rows))), facts)
        self.assertEqual(sum("runs" in f and "taps" in f for f in facts), 1)
