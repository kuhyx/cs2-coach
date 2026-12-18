"""coach.inputs: counter-strafe classes from input logs, live/broken logs, the CLI."""
from __future__ import annotations

import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import history as IN_H
from coach import inputs as IN

ANCHOR = "# anchor unix=1000.000 xtime=0\n"


def log(lines: list[str], anchor: str = ANCHOR, name: str = "a.csv.gz", d: Path | None = None) -> Path:
    p = (d or Path(tempfile.mkdtemp())) / name
    with gzip.open(p, "wt") as f:
        f.write(anchor + "".join(ln + "\n" for ln in lines))
    return p


# one first shot of each class, >500 ms apart
CLASSES = [
    "# a comment that is not the anchor",
    "1000,b+,1,,", "1100,b+,1,,",            # still; then a follow-up shot, not a first shot
    "2000,k+,a,,", "2100,b+,1,,",            # moving
    "3000,k-,a,,", "3100,b+,1,,",            # released, no counter-tap
    "4000,k+,a,,", "4300,k-,a,,", "4310,k+,d,,", "4360,k-,d,,", "4400,b+,1,,",  # counter-strafe
    "4450,m,,1.00,2.00", "4460,b+,3,,",
]


class AnalyzeLogTest(unittest.TestCase):
    def test_every_class_once(self) -> None:
        r = IN.analyze_log(log(CLASSES))
        self.assertEqual(r["counts"], {"still": 1, "moving": 1, "counter": 1, "release": 1})
        self.assertEqual((r["first_shots"], r["still_pct"], r["counter_of_moving_stops_pct"]), (4, 25.0, 33.3))
        self.assertEqual(r["median_stop_to_shot_ms"], 70)  # release: 100 ms; counter: 40 ms after d up

    def test_a_release_still_sliding_is_moving(self) -> None:
        lines = CLASSES + ["6000,k+,d,,", "6400,k-,d,,", "6700,b+,1,,"]  # released 300 ms before: stopped
        r = IN.analyze_log(log(lines), slide_ms=IN.SLIDE_MS)  # the 100 ms release at 3100 still slid
        self.assertEqual(r["counts"], {"still": 1, "moving": 2, "counter": 1, "release": 1})
        self.assertEqual(r["median_stop_to_shot_ms"], 100)
        w = IN.analyze_log_window([log(lines)], [(1000, 1010)], slide_ms=IN.SLIDE_MS)
        self.assertEqual((w["moving_pct"], w["release_pct"]), (40.0, 20.0))
        self.assertEqual(IN.analyze_log(log(lines))["counts"]["release"], 2)  # DM and the review: unchanged

    def test_only_shots_inside_the_windows(self) -> None:
        p = log(CLASSES)
        r = IN.analyze_log(p, [(1000.5, 2.5e3)])  # unix 1000.5 .. ; shots at 1001, 1002.1, 1003.1, 1004.4
        self.assertEqual(r["first_shots"], 4)
        r = IN.analyze_log(p, [(1002.0, 1003.5)])
        self.assertEqual(r["counts"], {"still": 0, "moving": 1, "counter": 0, "release": 1})

    def test_windows_need_an_anchor(self) -> None:
        p = log(CLASSES, anchor="# anchor broken\n")
        self.assertEqual(IN.analyze_log(p, [(0, 1e12)])["first_shots"], 0)
        self.assertEqual(IN.analyze_log(p)["first_shots"], 4)

    def test_not_a_gzip_log_is_empty(self) -> None:
        p = Path(tempfile.mkdtemp()) / "x.csv.gz"
        p.write_text("1000,b+,1,,\n")
        r = IN.analyze_log(p)
        self.assertEqual((r["first_shots"], r["still_pct"], r["median_stop_to_shot_ms"]), (0, None, None))

    def test_live_log_reads_up_to_the_last_flushed_block(self) -> None:
        p = log(CLASSES)
        p.write_bytes(p.read_bytes()[:-8])  # trailer missing: EOFError at the end
        self.assertEqual(IN.analyze_log(p)["first_shots"], 4)


class InputEventsTest(unittest.TestCase):
    def test_events_in_range_across_files(self) -> None:
        d = Path(tempfile.mkdtemp())
        a = log(["250,k+,w,,", "# note", "2000,b+,1,,", "9000,b-,1,,"], anchor="0,k+,w,,\n" + ANCHOR, name="a", d=d)
        b = log(["500,m,,1.00,2.00"], anchor="# anchor unix=1001.000 xtime=0\n", name="b", d=d)
        got = list(IN.input_events([a, d / "missing", b], 1000.001, 1002.0))
        self.assertEqual(got, [(1000.25, "k+", "w"), (1002.0, "b+", "1"), (1001.5, "m", "")])

    def test_broken_files_keep_what_was_readable(self) -> None:
        d = Path(tempfile.mkdtemp())
        cut = log(["100,k+,w,,"] * 2000, name="cut", d=d)
        cut.write_bytes(cut.read_bytes()[:-8])
        bad = log(["x,k+,w,,"], name="bad", d=d)                           # ValueError
        noanchor = log(["100,k+,w,,"], anchor="# anchor ?\n", name="n", d=d)
        got = list(IN.input_events([cut, bad, noanchor], 0, 1e12))
        self.assertEqual(len(got), 2000)


class WindowTest(unittest.TestCase):
    def test_sums_logs(self) -> None:
        p = log(CLASSES)
        r = IN.analyze_log_window([p, p], [(1000, 1010)])
        self.assertEqual((r["first_shots"], r["moving_pct"]), (8, 25.0))
        self.assertEqual(r["counter_of_moving_stops_pct"], 33.3)  # counter of counter, release, moving
        self.assertEqual(r["median_stop_to_shot_ms"], 70)  # 100, 40 ms from each log
        still = IN.analyze_log_window([log(["1000,b+,1,,"])], [(1000, 1010)])  # still only
        self.assertEqual((still["counter_of_moving_stops_pct"], still["median_stop_to_shot_ms"]), (None, None))

    def test_shot_times_in_order(self) -> None:
        shots: list = []
        IN.analyze_log_window([log(CLASSES), log(CLASSES[:3], anchor="# anchor unix=1000.500 xtime=0\n")], [(1000, 1010)], shots)
        self.assertEqual(shots, [(1001.0, "still"), (1001.5, "still"), (1002.1, "moving"), (1003.1, "release"), (1004.4, "counter")])
        IN.analyze_log(log(CLASSES), None, shots)  # no windows: no unix times
        self.assertEqual(len(shots), 5)

    def test_nothing_to_score(self) -> None:
        self.assertIsNone(IN.analyze_log_window([], [(0, 1)]))
        self.assertIsNone(IN.analyze_log_window([log(CLASSES)], []))
        self.assertIsNone(IN.analyze_log_window([log(CLASSES)], [(0, 1)]))  # no shot inside


class NoShotDrillTest(unittest.TestCase):
    """Review 1797515461: knife swings in the timings drill read as 14 first shots, 92.9 % moving."""

    def history(self, *recs: dict) -> None:
        IN_H.HISTORY.write_text("".join(json.dumps(r) + "\n" for r in recs))

    def test_windows_of_drills_without_shooting(self) -> None:
        self.history({"drill": "flow", "started": 1000, "ended": 1002.5, "why": "dropped"},
                     {"drill": "timings", "started": 5000, "ended": 5100},
                     {"drill": "strafe", "started": 2000, "ended": 3000},   # he shoots there
                     {"drill": "flow", "started": 6000})                    # no end: no window
        self.assertEqual(IN.no_shot_windows(), [(1000, 1002.5), (5000, 5100)])

    def test_no_drills_no_windows(self) -> None:
        self.history({"drill": "flow", "started": 1000, "ended": 1002.5})
        with mock.patch.object(IN, "DRILLS", Path("/nonexistent")):
            self.assertEqual(IN.no_shot_windows(), [])

    def test_clicks_in_them_are_no_shots_anywhere(self) -> None:
        self.history({"drill": "flow", "started": 1000, "ended": 1002.5})  # the still and moving shots
        r = IN.analyze_log(log(CLASSES))  # ingest's whole-log report
        self.assertEqual((r["first_shots"], r["no_shot_clicks"], r["counts"]["counter"]), (2, 2, 1))
        r = IN.analyze_log_window([log(CLASSES)], [(1000, 1010)])  # a review, DM, a scored drill
        self.assertEqual((r["first_shots"], r["release_pct"]), (2, 50.0))
        self.assertIsNone(IN.analyze_log_window([log(CLASSES[:3])], [(1000, 1010)]))
        self.assertEqual(IN.analyze_log(log(CLASSES), skip=[])["first_shots"], 4)
        self.assertEqual(IN.analyze_log(log(CLASSES, anchor="# anchor ?\n"))["first_shots"], 4)  # no unix times


class MainTest(unittest.TestCase):
    def run_main(self, argv: list[str], inputs: Path) -> list[dict]:
        with mock.patch.object(IN, "INPUTS", inputs), mock.patch("sys.argv", ["inputs", *argv]), \
                mock.patch("builtins.print") as out:
            IN.main()
        return [json.loads(c.args[0]) for c in out.call_args_list]

    def test_given_logs(self) -> None:
        p = log(CLASSES)
        self.assertEqual([r["log"] for r in self.run_main([str(p), str(p)], Path("/nonexistent"))], ["a.csv.gz"] * 2)

    def test_newest_log_by_default(self) -> None:
        d = Path(tempfile.mkdtemp())
        log([], name="2026-01-01_000000.csv.gz", d=d)
        log(CLASSES, name="2026-02-01_000000.csv.gz", d=d)
        (r,) = self.run_main([], d)
        self.assertEqual((r["log"], r["first_shots"]), ("2026-02-01_000000.csv.gz", 4))

    def test_no_logs_yet(self) -> None:
        with self.assertRaises(SystemExit) as e:
            self.run_main([], Path(tempfile.mkdtemp()))
        self.assertIn("no input logs yet", str(e.exception))


if __name__ == "__main__":
    unittest.main()
