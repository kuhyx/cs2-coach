"""The trade drill's killer mark (review 1797606066): coach.tradehint, its rule as Model.cs Progress.Record."""
from __future__ import annotations

import re
import unittest

from coach import tradedrill as T
from coach import tradehint as H
from coach.paths import ROOT


def rep(spot: int, result: str, saw: float | None = None, hint: bool | None = None) -> dict:
    r = {"spot": spot, "result": result, "traded": result == "traded", "saw_s": saw}
    return r if hint is None else r | {"hint": hint}


class RuleTest(unittest.TestCase):
    def test_a_miss_unseen_or_noshot_hints_the_next_2_reps_of_its_spot(self) -> None:
        reps = [rep(1, "missed_unseen"), rep(2, "traded", 0.4), rep(1, "lost", 2.0), rep(1, "lost", 3.0)]
        self.assertEqual(H.hinted(reps), [False, False, True, True])
        reps = [rep(1, "missed_noshot", 1.2), rep(1, "traded", 1.5), rep(1, "traded", 1.5), rep(1, "traded", 1.5)]
        self.assertEqual(H.hinted(reps), [False, True, True, False])

    def test_two_non_trades_in_a_row(self) -> None:
        reps = [rep(1, "lost", 1.5), rep(1, "traded", 2.0), rep(1, "missed_late", 1.1), rep(1, "lost", 1.3),
                rep(1, "traded", 1.4), rep(1, "traded", 1.4)]
        self.assertEqual(H.hinted(reps), [False, False, False, False, True, True])

    def test_still_missed_renews_and_a_fast_sight_ends_them(self) -> None:
        reps = [rep(1, "missed_unseen"), rep(1, "missed_unseen"), rep(1, "lost", 1.5), rep(1, "lost", 1.5),
                rep(1, "lost", 0.6), rep(1, "traded", 2.0)]
        self.assertEqual(H.hinted(reps), [False, True, True, True, True, False])
        # seen fast on a missed_noshot: no hint after it
        self.assertEqual(H.hinted([rep(1, "missed_noshot", 0.3), rep(1, "lost", 0.2)]), [False, False])

    def test_hint_ok(self) -> None:
        good = [rep(1, "missed_unseen", hint=False), rep(1, "traded", 0.5, hint=True), rep(1, "traded", 0.5, hint=False)]
        self.assertTrue(H.hint_ok(good))
        self.assertFalse(H.hint_ok([good[0], good[1] | {"hint": False}, good[2]]))  # the mark missing
        self.assertFalse(H.hint_ok([rep(1, "traded", 0.5, hint=False)]))  # no hinted rep seen
        self.assertIn(H.CHECK, dict(T.test_checks([])))
        self.assertIn("hint", T.TEST_FIELDS)


class PluginTest(unittest.TestCase):
    def test_the_constants_are_the_plugins(self) -> None:
        cs = (ROOT / "plugins" / "TradeDrill" / "Model.cs").read_text()
        self.assertIn(f"HintReps = {H.HINT_REPS}, HintRow = {H.HINT_ROW};", cs)
        self.assertRegex(cs, rf"HintSawS = {H.HINT_SAW_S:g}f;")
        self.assertIn(" or ".join(f'"{t}"' for t in H.TRIGGERS), cs)
        self.assertTrue(re.search(r"if \(sawS < HintSawS\) Hints\[i\] = 0;", cs))
