"""coach.strafehold (idea 1798650748-3): the counter key's release on the row, and the review's share of shots with it down."""
from __future__ import annotations

import unittest

from coach import sessionreview, strafehold, strafeseed, strafetaps
from coach.paths import ROOT

PLUGIN = ROOT / "plugins/StrafeDrill"


def row(tap: float | None, hold: float | None = None, down: bool | None = None, moving: bool = False, kind: str = "duel") -> dict:
    lift = tap - hold if tap is not None and hold is not None else None
    return {"result": "won", "stop": "counter", "moving": moving, "kind": kind, "tap_ms": tap,
            "hold_ms": hold, "lift_to_shot_ms": lift, "key_down_at_shot": down}


def lifted(tap: float, hold: float, **k) -> dict:
    return row(tap, hold, False, **k)


OLD = {"result": "won", "stop": "late", "moving": False, "tap_ms": 248.0, "kind": "tap"}  # a row from before the fields


class HoldTest(unittest.TestCase):
    def brief(self, rows: list[dict], drill: str = "strafe") -> str | None:
        return strafehold.brief({"drill": drill, "rows": rows}).get("strafe_key_down")

    def test_brief(self) -> None:
        rows = [lifted(249, 88, kind="tap"), lifted(261, 88, kind="tap"), lifted(351, 96, kind="tap"), row(90, None, True, kind="tap"),
                row(80, None, True), row(120, None, True, moving=True), row(None), OLD]
        self.assertEqual(self.brief(rows), "stopped first shots after a real counter tap, fired with the counter key still down: "
                         "tap-and-click reps: 1 of 4 (25 %), the others clicked a median 173 ms after lifting it (held 88 ms); "
                         "duel spots: 1 of 1 (100 %)")

    def test_brief_none(self) -> None:
        self.assertIsNone(self.brief([OLD, row(None), lifted(249, 88, moving=True)]))
        self.assertIsNone(self.brief([lifted(249, 88)], "dm"))
        self.assertEqual(strafehold.brief({"drill": "strafe"}), {})

    def test_review_has_it(self) -> None:
        rec = {"drill": "strafe", "started": 1.0, "ended": 2.0, "evidence": {"wins": []}, "rows": [lifted(249, 88)]}
        self.assertIn("duel spots: 0 of 1 (0 %)", sessionreview.brief(rec, [])["strafe_key_down"])

    def test_fits(self) -> None:
        for r in (OLD, row(None), row(700), row(63, None, True), lifted(249, 88), lifted(94, 94), {**lifted(249, 88), "tap_ms": 250}):
            self.assertTrue(strafehold.fits(r), r)
        for r in (row(249, 88, True), row(249, 88), row(249, None, False), lifted(90, 0), {**lifted(249, 88), "tap_ms": 252}):
            self.assertFalse(strafehold.fits(r), r)

    def test_checks(self) -> None:
        ok = [row(94, None, True, kind=strafetaps.KIND), lifted(249, 88), row(None), {"event": "start"}]
        self.assertEqual(strafehold.checks(ok), [(strafehold.CHECK, True)])
        for bad in (ok[:1], ok[1:], [ok[0], lifted(94, 94)], [*ok, row(249, 88)], []):
            self.assertEqual(strafehold.checks(bad), [(strafehold.CHECK, False)])
        self.assertIn((strafehold.CHECK, True), strafeseed.test_checks(ok))
        self.assertTrue(set(strafehold.FIELDS) <= set(strafeseed.TEST_SHOW))

    def test_plugin(self) -> None:
        hold, judge, big = ((PLUGIN / f"StrafeDrill.{f}.cs").read_text() for f in ("Hold", "Judge", "Big"))
        for f in strafehold.FIELDS:
            self.assertIn(f'["{f}"] = ', judge)
        self.assertIn('$", held {_holdMs:0} ms, clicked {_liftMs:0} ms after lifting"', hold)
        self.assertIn("+ HoldText()", big)  # his console, not the HUD: BigRow has no such call
        self.assertEqual(big.count("HoldText"), 1)
        self.assertLess(judge.index("Hold(keys, now);"), judge.index("_keys = keys;"))


if __name__ == "__main__":
    unittest.main()
