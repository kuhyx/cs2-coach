"""coach.analyze's command line and its small helpers (its metrics: tests/test_demo_analyze.py)."""
from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pandas as pd

from coach import analyze as A

ME = "76561190000000001"


class HelpersTest(unittest.TestCase):
    def test_sid(self) -> None:
        self.assertEqual(A._sid(ME), ME)
        self.assertEqual(A._sid(ME + ".0"), ME)
        self.assertEqual(A._sid(76561190000000001), ME)
        for v in (None, float("nan"), "", "0", "nan", "None", 0):
            self.assertIsNone(A._sid(v), v)

    def test_live(self) -> None:
        df = pd.DataFrame({"a": [1, 2]})
        self.assertIs(A._live(df), df)
        self.assertEqual(list(A._live(pd.DataFrame({"a": [1, 2], "is_warmup_period": [True, False]})).a), [2])
        empty = A._live([])  # demoparser2's [] for an event a drill demo lacks
        self.assertTrue(empty.empty)
        self.assertEqual(list(empty.columns), A.NO_EVENT)


class MainTest(unittest.TestCase):
    def setUp(self) -> None:
        self.matches = Path(tempfile.mkdtemp()) / "reports" / "matches"
        p = mock.patch.object(A, "MATCHES", self.matches)
        p.start()
        self.addCleanup(p.stop)

    def main(self, *argv: str, sid: str | None = None) -> tuple[mock.Mock, str]:
        buf = io.StringIO()
        with mock.patch("sys.argv", ["analyze", *argv]), mock.patch.object(A, "steamid64", return_value=sid), \
                mock.patch.object(A, "analyze", return_value={"kills": 3}) as an, redirect_stdout(buf):
            A.main()
        return an, buf.getvalue()

    def test_explicit_player_and_save(self) -> None:
        an, out = self.main("/x/m1.dem", "--player", ME, "--save")
        an.assert_called_once_with(Path("/x/m1.dem"), ME)
        self.assertEqual(json.loads(out), {"kills": 3})
        self.assertEqual(json.loads((self.matches / "m1.json").read_text()), {"kills": 3})

    def test_logged_in_player_no_save(self) -> None:
        an, _ = self.main("/x/m1.dem", sid="765")
        an.assert_called_once_with(Path("/x/m1.dem"), "765")
        self.assertFalse(self.matches.exists())

    def test_no_player(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            self.main("/x/m1.dem")
        self.assertIn("no --player", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
