"""coach.strafelate's real taps (idea 1798650060-3): RELEASED <up_ms> ms when his last tap was not the stop, the row's
real_tap, and the review's two numbers: the share of real taps and their median tap to shot."""
from __future__ import annotations

import unittest

from coach import drillframes, strafebig, strafelate, strafeseed
from coach.paths import ROOT

PLUGIN = ROOT / "plugins/StrafeDrill"
OLD = {"result": "won", "moving": False}  # a row before real_tap


def old(stop: str, tap: float | None, up: float | None, **kw) -> dict:
    return OLD | {"stop": stop, "tap_ms": tap, "up_ms": up, **kw}


def new(stop: str, tap: float | None, up: float | None, real: bool | None, hud: str, **kw) -> dict:
    return old(stop, tap, up, real_tap=real, hud_result=hud, late_ms=tap if stop == "late" else None, **kw)


LATE = new("late", 190, 180, True, "LATE 190 ms")
LET_GO = new("release", 487, 250, False, "RELEASED 250 ms")


def said(reps: list[dict]) -> bool:
    return dict(strafelate.checks(reps))[strafelate.RELEASED]


class RealTest(unittest.TestCase):
    def test_the_rows_word_wins(self) -> None:
        self.assertEqual([strafelate.real(old("still", 700, 700, real_tap=v)) for v in (True, False, None)], [True, False, None])

    def test_old_rows_by_their_times(self) -> None:
        for want, r in ((True, old("release", 300, 220)), (False, old("release", 300, 219)), (False, old("still", 1330, 643)),
                        (False, old("release", 178, 319)),  # let go first, the tap 141 ms later
                        (False, old("still", None, 519)), (None, old("late", 300, None)), (None, OLD), (None, OLD | {"tap_ms": 300}),
                        (None, old("still", 481, 184)),  # let go when he was slow already: not his stop either
                        (True, old("still", 310, 240))):
            self.assertIs(strafelate.real(r), want, r)

    def test_score_and_the_reviews_line(self) -> None:
        rows = [old("late", 300, 290), old("counter", 90, 90), old("late", 400, 380), old("still", 1330, 643), old("still", 481, 184),
                old("moving", 20, 20, moving=True), old("late", 200, 200, kind="tap"), {"event": "complete"}]
        s = strafeseed.score(rows)
        self.assertEqual((s["real_tap_pct"], s["real_tap_ms"]), (75.0, 300))
        self.assertEqual(drillframes.brief({"drill": "strafe", "rows": rows})["strafe_real_taps"],
                         "real counter taps (the other key within 80 ms of letting go): 3 of 4 stopped first shots (75.0 %), "
                         "a median 300 ms from tap to shot; the rest just let go")
        self.assertTrue(strafelate.brief({"drill": "strafe", "rows": [LET_GO]})["strafe_real_taps"].endswith(
            "0 of 1 stopped first shots (0.0 %); the rest just let go"))

    def test_rows_that_cannot_tell_give_no_number(self) -> None:
        s = strafeseed.score([OLD | {"stop": "still"}])
        self.assertEqual((s["real_tap_pct"], s["real_tap_ms"]), (None, None))
        for rec in ({"drill": "strafe", "rows": [OLD]}, {"drill": "strafe", "rows": None}, {"drill": "peeks", "rows": [LET_GO]}):
            self.assertEqual(strafelate.brief(rec), {})

    def test_self_test_check(self) -> None:
        bare = new("release", 487, 90, None, "RELEASED")
        self.assertTrue(said([LATE, LET_GO, bare, LET_GO | {"result": "unfinished", "hud_result": "FINISH 40"}]))
        self.assertFalse(said([LATE, bare]))  # no RELEASED <ms> played
        self.assertFalse(said([LET_GO, LATE | {"real_tap": False}]))
        self.assertFalse(said([LET_GO, LET_GO | {"hud_result": "RELEASED"}]))
        self.assertFalse(said([LET_GO, bare | {"hud_result": "RELEASED 90 ms"}]))
        self.assertFalse(said([LET_GO, OLD]))  # a row without real_tap
        self.assertTrue(strafelate.checks([LATE, LET_GO])[0][1])  # a change of direction 487 ms before is no LATE
        self.assertTrue({"real_tap", "up_ms", "hud_result"} <= set(strafeseed.TEST_SHOW))

    def test_the_hud_word_is_one_sentence(self) -> None:
        self.assertTrue(strafebig.one_sentence({"hud_lines": 1, "hud_result": "RELEASED 643 ms"}))

    def test_the_plugin(self) -> None:
        src = {n: (PLUGIN / f"StrafeDrill.{n}.cs").read_text() for n in ("Released", "Judge", "Late", "Peek", "Miss")}
        self.assertIn(f"PeekCounterS = {strafelate.REAL_MS / 1000}f", src["Peek"])
        slow = [float(src["Judge"].split(f"{n} = ")[1].split("f")[0]) for n in ("HistS", "TapGraceS")]
        self.assertEqual(strafelate.SLOW_MS, round(1000 * (slow[0] - slow[1])))
        self.assertIn('$"RELEASED {ms:0} ms"', src["Released"])
        self.assertIn('["real_tap"] = _realTap', src["Late"])
        self.assertIn("_realTap != true", src["Late"])
        kind = src["Judge"].split("string StopKind(")[1]
        self.assertLess(kind.index("LetGo(now);"), kind.index("HowStopped();"))  # it reads _upMs
        self.assertLess(kind.index("HowStopped();"), kind.index("Late(Countered("))  # ...and Late reads it


if __name__ == "__main__":
    unittest.main()
