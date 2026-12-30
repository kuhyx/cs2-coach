"""coach.strafeopening: the tap-and-click opening once a day (idea 1798650748-0, StrafeDrill.Opening.cs)."""
from __future__ import annotations

import unittest

from coach import drillframes, strafeopening as O, strafeseed, strafetaps
from coach.paths import ROOT
from tests.test_strafetaps import ad, tap

PLUGIN = ROOT / "plugins" / "StrafeDrill"


def found(r: dict, reps: int, end: str | None = None) -> dict:
    return r | {"tap_before": {"reps": reps, "end": end}}


class BriefTest(unittest.TestCase):
    def line(self, rows: list[dict]) -> str | None:
        return drillframes.brief({"drill": "strafe", "rows": rows}).get("strafe_opening_before")

    def test_the_review_line(self) -> None:
        had = "today's tap-and-click opening had 25 reps in an earlier session and "
        self.assertEqual(self.line([found(ad(), 25, "cap")]), had + "stopped at its cap, so none here")
        self.assertEqual(self.line([found(ad(), 25, "clean")]), had + "ended clean, so none here")
        self.assertEqual(self.line([found(tap(), 25), ad()]), had + "was cut off, and went on here")
        self.assertIsNone(self.line([ad(), tap(tap_before=None)]))  # an old row, a first session
        self.assertEqual(O.brief({"drill": "dm", "rows": [found(ad(), 25)]}), {})

    def test_a_session_with_no_opening_scores_and_reads(self) -> None:
        rows = [found(ad(t=i), 25, "cap") for i in range(3)]
        self.assertEqual(strafeseed.score(rows), strafeseed.score([ad(t=i) for i in range(3)]))
        self.assertNotIn("strafe_opening", drillframes.brief({"drill": "strafe", "rows": rows}))

    def test_the_blocks_after_an_earlier_cap(self) -> None:
        got = drillframes.brief({"drill": "strafe", "rows": [found(r, 25, "cap") for r in (ad(), tap(tap_back=1))]})
        self.assertIn("stopped at its cap", got["strafe_opening_before"])
        self.assertIn("1 blocks: 1 reps", got["strafe_tap_back"])
        self.assertNotIn("strafe_opening", got)

    def test_a_short_session(self) -> None:
        got = strafetaps.brief({"drill": "strafe", "rows": [found(tap(tap_end="time"), 19), ad()]})
        self.assertEqual(got["strafe_opening"], "tap-and-click opening: 1 reps, 1 counter-strafes, cut at half the time of a "
                                                "session under 5 minutes, the day's next one goes on")
        self.assertIn("had 19 reps", got["strafe_opening_before"])


class ChecksTest(unittest.TestCase):
    def test_the_second_starts(self) -> None:
        first, on = [tap()] * 5, [found(tap(), 1)] * 2
        rest = [found(ad(), 3, "clean"), found(tap(tap_back=1), 3, "clean"), {"event": "complete"}]
        self.assertEqual(O.checks(first + on + rest), [(O.ONCE, True)])
        self.assertIn((O.ONCE, True), strafeseed.test_checks(first + on + rest[:2]))
        for name, reps in {"none": [], "never again": first + [ad()], "not skipped": first + on + [found(tap(), 3, "clean")] + rest,
                           "from the start": first + [tap()] * 2 + rest, "a rep lost": first + on[:1] + rest}.items():
            with self.subTest(name):
                self.assertEqual(O.checks(reps), [(O.ONCE, False)])


class PluginTest(unittest.TestCase):
    def test_the_plugin(self) -> None:
        code = (PLUGIN / "StrafeDrill.Opening.cs").read_text()
        for s in (f"ShortMin = {O.SHORT_MIN}f;", '_d.Test || _d.Session?.Day?.StartsWith("test") == true ? "opening.test.json"',
                  "o.Day != day", "secondsLeft <= minutes * 30", '[JsonPropertyName("day")]', '"reps"', '"end"'):
            self.assertIn(s, code)
        self.assertIn("_tally.Load(k); else OpeningTake();", (PLUGIN / "StrafeDrill.cs").read_text())  # never after a hot reload
        self.assertIn("TapBefore? Before = null", (PLUGIN / "Model.cs").read_text())
        taps = (PLUGIN / "StrafeDrill.Taps.cs").read_text()
        for s in ("Before = k.Before;", "OpeningSay();", "OpeningKeep();", "OpeningHalf();", '["tap_before"]'):
            self.assertIn(s, taps)


if __name__ == "__main__":
    unittest.main()
