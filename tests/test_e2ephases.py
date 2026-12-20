"""coach.e2ephases: each phase of an e2e booked, one line."""
import unittest
from pathlib import Path
from unittest import mock

from coach import e2ephases


class PhasesTest(unittest.TestCase):
    def test_marks_book_the_time_since_the_last_one_and_add_up(self) -> None:
        with mock.patch("time.monotonic", side_effect=[100.0, 101.5, 104.0, 105.0]):
            e2ephases.start()
            e2ephases.mark("build")
            e2ephases.mark("play")
            e2ephases.mark("build")
        self.assertEqual(e2ephases.report(), "phases: build 2.5 s, play 2.5 s, total 5.0 s")

    def test_a_new_start_forgets_the_old_run(self) -> None:
        with mock.patch("time.monotonic", side_effect=[1.0, 2.0, 10.0]):
            e2ephases.start()
            e2ephases.mark("sync")
            e2ephases.start()
        self.assertEqual(e2ephases.report(), "phases: total 0.0 s")

    def test_the_e2e_says_its_phases_on_stderr(self) -> None:
        src = (Path(__file__).parent.parent / "tools/peekserver/e2e.py").read_text()
        self.assertIn("print(ph.report(), file=sys.stderr)", src)
