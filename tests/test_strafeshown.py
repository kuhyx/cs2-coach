"""Only clicks while the bot was there count in the review's first_shots (coach/strafeshown.py, idea 1798650060-7)."""
from __future__ import annotations

import gzip
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import inputs, sessionreview, strafeseed
from coach import strafeshown as S

PLUGIN = Path(__file__).parents[1] / "plugins" / "StrafeDrill"
T0 = 1798650000.0
WINS = [(T0, T0 + 60)]


def counter(t: float) -> list[tuple[float, str]]:
    """D held, let go, A tapped 10 ms before the click at `t` (s after T0)."""
    return [(t - 0.5, "k+,d"), (t - 0.03, "k-,d"), (t - 0.03, "k+,a"), (t - 0.01, "k-,a"), (t, "b+,1")]


def release(t: float) -> list[tuple[float, str]]:
    return [(t - 0.5, "k+,d"), (t - 0.2, "k-,d"), (t, "b+,1")]


def still(t: float) -> list[tuple[float, str]]:
    return [(t, "b+,1")]


# rep 1: 0 to 6 s, the bot at 4 s: a click at the empty wall (2 s), then one at the bot (5 s); between the reps (8 s);
# rep 2: 10 to 16 s, the bot at 12 s, a counter-strafe at 14 s; rep 3: no bot, a click at 20 s
CLICKS = counter(2) + release(5) + still(8) + counter(14) + still(20)
ROWS = [{"event": "ready", "t": T0}, {"result": "shot", "shown_t": T0 + 4, "t": T0 + 6},
        {"result": "won", "shown_t": T0 + 12, "t": T0 + 16}, {"result": "parked", "shown_t": None, "t": T0 + 25}]
REC = {"drill": "strafe", "started": T0, "ended": T0 + 60, "rows": ROWS}


def old(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "shown_t"} for r in rows]


class ReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log(CLICKS)
        p = mock.patch.object(inputs, "no_shot_windows", return_value=[])
        p.start()
        self.addCleanup(p.stop)

    def log(self, events: list[tuple[float, str]]) -> None:
        self.logs = [self.dir / "k.csv.gz"]
        with gzip.open(self.logs[0], "wt") as f:
            f.write(f"# anchor unix={T0} xtime=5000\n")
            f.writelines(f"{5000 + round(t * 1000)},{e}\n" for t, e in events)

    def test_only_clicks_at_the_bot_count(self) -> None:
        firsts: list = []
        stops: dict = {}
        got = S.of(REC, self.logs, WINS, firsts, stops)
        self.assertEqual((got["first_shots"], got["counter_pct"], got["release_pct"], got["still_pct"]), (2, 50.0, 50.0, 0.0))
        self.assertEqual(got["before_he_showed"], {"first_shots": 3, "counter": 1})
        self.assertEqual(firsts, [(T0 + 5, "release"), (T0 + 14, "counter")])  # the stills' shots too
        self.assertEqual(stops, {T0 + 5: 200, T0 + 14: 10})
        self.assertEqual(S.note(REC), S.NEW)

    def test_an_old_session_keeps_its_number(self) -> None:
        today = inputs.analyze_log_window(self.logs, WINS)
        self.assertEqual((today["first_shots"], today["counter_pct"]), (5, 40.0))
        mixed = ROWS[:2] + old(ROWS[2:])  # the plugin was reloaded with the new build in mid-session
        for rec in (REC | {"rows": old(ROWS)}, REC | {"rows": mixed}, REC | {"rows": []}, REC | {"rows": None}, REC | {"drill": "peeks"}):
            self.assertEqual(S.of(rec, self.logs, WINS), today)
        self.assertEqual(S.note(REC | {"rows": mixed}), S.OLD)
        self.assertIsNone(S.note(REC | {"drill": "peeks"}))

    def test_no_shot_at_the_bot(self) -> None:
        self.log(counter(2))
        firsts: list = []
        self.assertEqual(S.of(REC, self.logs, WINS, firsts), {"first_shots": 0, "before_he_showed": {"first_shots": 1, "counter": 1}})
        self.assertEqual(firsts, [])
        self.log([])
        self.assertIsNone(S.of(REC, self.logs, WINS))
        self.assertIsNone(S.of(REC, [], WINS))

    def test_the_review_reads_it(self) -> None:
        with mock.patch.object(sessionreview, "_logs", return_value=self.logs), \
                mock.patch.object(sessionreview, "find_demo", return_value=None), \
                mock.patch.object(sessionreview.history, "load", return_value=[]):
            b = sessionreview.brief(REC, [], {})
            self.assertEqual((b["first_shots"]["counter_pct"], b["first_shots_note"]), (50.0, S.NEW))
            b = sessionreview.brief(REC | {"rows": old(ROWS)}, [], {})
            self.assertEqual((b["first_shots"]["counter_pct"], b["first_shots_note"]), (40.0, S.OLD))


class ChecksTest(unittest.TestCase):
    def test_the_e2e_checks(self) -> None:
        def rep(**k: object) -> dict:
            return {"result": "shot", "t": T0 + 6, "secs": 5.0, "shown_t": T0 + 4, "early_shots": 0, "speed": 3.0} | k
        parked = rep(result="parked", shown_t=None, speed=None)
        good = [rep(early_shots=1), rep(), parked, {"event": "complete", "t": T0 + 9}]
        self.assertEqual(S.checks(good), [(S.EARLY, True), (S.TIMES, True)])
        for c in S.checks(good):
            self.assertIn(c, strafeseed.test_checks(good))
        self.assertEqual(S.checks([rep()]), [(S.EARLY, False), (S.TIMES, True)])
        for bad in (rep(shown_t=T0 + 0.5), rep(shown_t=T0 + 7), rep(shown_t=None), old([parked])[0]):
            self.assertEqual(S.checks([*good, bad])[1], (S.TIMES, False))  # before the rep, after it, none, no key
        self.assertEqual(S.checks([parked])[1], (S.TIMES, False))  # no bot ever showed


class PluginTest(unittest.TestCase):
    def test_the_plugin_writes_it(self) -> None:
        code = (PLUGIN / "StrafeDrill.Shown.cs").read_text()
        for s in ("[GameEventHandler]", "_phase == Phase.Wait && _d.IsMe(e.Userid)", '["shown_t"] = _shownAt is { } at', '["early_shots"]',
                  '_d.Console($"shots before he showed: {n}, not in the counter-strafe number")'):
            self.assertIn(s, code)
        self.assertNotIn("_d.Flash", code)  # nothing on his screen
        for f, s in (("StrafeDrill.cs", "_d.Console(_tally.Footer(0)); EarlyEnd();"), ("StrafeDrill.Judge.cs", ".Concat(ShownRow())"),
                     ("StrafeDrill.Away.cs", "TestEarly(me, s);"), ("Model.cs", "(TowardWait, Early) = (k.TowardWait, k.Early);"),
                     ("Model.cs", "TowardWait, Early, TapReps,")):
            self.assertIn(s, (PLUGIN / f).read_text())


if __name__ == "__main__":
    unittest.main()
