"""The xhair drill's "moving" reps, swinging through the head (idea 1797771641-1): coach.xhairmoving."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

from coach import review, xhairchecks, xhairmoving, xhairscore

CHECK = ("moving_on logged on every rep, true only over the gun's accurate speed on his head and no clean win "
         "(the test bot's crosshair never gets onto his head, so it stays false)")
SLOW = Path(__file__).resolve().parent.parent / "plugins" / "XhairReplay" / "XhairReplay.Slow.cs"


def rep(on: float | None, won: bool = False, spot: int = 15, mv: bool | None = None, lim: float = 81.6) -> dict:
    r = {"result": "won" if won else "lost", "won": won, "spot": spot, "label": "Long A", "speed_on": on, "still_limit": lim,
         "hits": 1 if won else 0, "head_hits": 1 if won else 0, "shots": 1, "first_head": True if won else None}
    return r if mv is None else r | {"moving_on": mv}


class MovingTest(unittest.TestCase):
    def test_expected_is_over_the_limit_and_no_clean_win(self) -> None:
        c = xhairscore.clean
        self.assertTrue(xhairmoving.expected(rep(162.0), c))
        self.assertFalse(xhairmoving.expected(rep(162.0, won=True), c))             # a clean win while moving: fine
        self.assertTrue(xhairmoving.expected(rep(162.0, won=True) | {"head_hits": 0}, c))  # won, not clean
        self.assertFalse(xhairmoving.expected(rep(50.0), c))                        # stopped
        self.assertFalse(xhairmoving.expected(rep(None), c))                        # never on his head
        self.assertFalse(xhairmoving.expected({"speed_on": 162.0}, c))              # no limit logged

    def test_moving_takes_the_row_then_its_speed(self) -> None:
        self.assertFalse(xhairmoving.moving(rep(162.0, mv=False), xhairscore.clean))
        self.assertTrue(xhairmoving.moving(rep(162.0), xhairscore.clean))          # an older row: from its speed

    def test_spot_rate_over_its_last_6(self) -> None:
        rs = [rep(150.0)] * 4 + [rep(10.0)] * 2 + [rep(111.0), rep(162.0), rep(140.0), rep(10.0), rep(10.0, won=True), rep(None)]
        m = xhairscore.spots(rs)["15"]["moving_on"]
        self.assertEqual(m, {"n": 3, "of": 6, "u_s": 140, "say": "counter-strafe before the edge"})
        m = xhairscore.spots([rep(162.0, mv=True), rep(10.0)])["15"]["moving_on"]
        self.assertEqual(m, {"n": 1, "of": 2, "u_s": 162, "say": None})
        self.assertIsNone(xhairscore.spots([rep(None, mv=True)])["15"]["moving_on"]["u_s"])  # no speed to tell

    def test_line_names_the_spots_at_3_of_6(self) -> None:
        rs = [rep(162.0), rep(111.0), rep(130.0), rep(10.0), rep(10.0, spot=2), rep(160.0, spot=2)]
        self.assertEqual(xhairmoving.line(xhairscore.score(rs)),
                         "moving on his head in 3+ of a spot's last reps: spot 15 Long A (3/4, 130 u/s): counter-strafe before the edge")
        self.assertIsNone(xhairmoving.line(xhairscore.score(rs[3:])))
        self.assertIsNone(xhairmoving.line({}))
        bare = {"spots": {"3": {"moving_on": {"n": 3, "of": 3, "u_s": None, "say": xhairmoving.LINE}}}}
        self.assertEqual(xhairmoving.line(bare), "moving on his head in 3+ of a spot's last reps: spot 3  (3/3): counter-strafe before the edge")

    def test_review_facts(self) -> None:
        rows = [rep(162.0), rep(111.0), rep(130.0)]
        h = [{"drill": "xhair", "date": "2026-12-20", "rows": rows}, {"drill": "xhair", "rows": rows[:1]}, {"drill": "peeks", "rows": rows}]
        self.assertEqual(xhairmoving.facts(h, xhairscore.score),
                         ["2026-12-20: moving on his head in 3+ of a spot's last reps: spot 15 Long A (3/3, 130 u/s): counter-strafe before the edge"])
        facts, _ = review.drill({"id": "xhair", "name": "Crosshair"}, h, [])
        self.assertIn("counter-strafe before the edge", "\n".join(facts))

    def test_check(self) -> None:
        c = xhairscore.clean
        self.assertEqual(xhairmoving.checks([rep(None, mv=False), rep(162.0, mv=True), rep(162.0, won=True, mv=False)], c), [(CHECK, True)])
        self.assertFalse(xhairmoving.checks([rep(None)], c)[0][1])                     # not logged
        self.assertFalse(xhairmoving.checks([rep(162.0, mv=False)], c)[0][1])          # moving, said not
        self.assertFalse(xhairmoving.checks([rep(10.0, mv=True)], c)[0][1])            # stopped, said moving
        self.assertFalse(xhairmoving.checks([{"event": "away"}], c)[0][1])             # no rep
        self.assertIn(CHECK, dict(xhairchecks.test_checks([rep(None, mv=False)])))

    def test_plugin_logs_it_with_the_same_rule(self) -> None:
        src = SLOW.read_text()
        self.assertIn('_movingOn = MovingOn(clean);', src)
        self.assertIn('["moving_on"] = _movingOn,', src)
        self.assertIn('$"MOVING {_speedOn:0} u/s ON HIS HEAD: stop before he shows"', src)  # the idea's sentence
        self.assertTrue(re.search(r"bool MovingOn\(bool clean\) => _speedOn > _stillLimit && !clean;", src))
