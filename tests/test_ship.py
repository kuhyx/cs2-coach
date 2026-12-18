"""tools/ship.py: the commit and its e2e at the same time, then the push."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("ship", REPO / "tools" / "ship.py")
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)


class Done:
    def __init__(self, code: int = 0, out: str = "") -> None:
        self.returncode, self.stdout = code, out

    def wait(self) -> int:
        return self.returncode


class ShipTest(unittest.TestCase):
    def test_drills_touched(self) -> None:
        self.assertEqual(S.drills_touched(["plugins/TradeDrill/TradeDrill.cs", "coach/x.py", "plugins/README.md"]), ["trade"])
        self.assertEqual(S.drills_touched(["plugins/Nope/A.cs"]), [])
        alld = S.drills_touched(["plugins/DrillCore/Keep.cs"])
        self.assertIn("trade", alld)
        self.assertGreater(len(alld), 3)

    def test_jobs(self) -> None:
        j = S.jobs("msg", ["trade"], deploy=True)
        self.assertEqual(j["commit"], ["git", "commit", "-q", "-m", "msg"])
        self.assertEqual(j["e2e-trade"][-3:], ["--drill", "trade", "--deploy"])
        self.assertNotIn("--deploy", S.jobs("m", ["trade"], deploy=False)["e2e-trade"])

    def test_run_all_starts_all_then_waits(self) -> None:
        said = []
        with mock.patch.object(S.subprocess, "Popen", side_effect=[Done(0), Done(1)]) as po:
            ok = S.run_all({"a": ["true"], "b": ["false"]}, say=said.append)
        self.assertFalse(ok)
        self.assertEqual(po.call_count, 2)
        self.assertEqual(said[0], "a: passed")
        self.assertIn("FAILED (1)", said[1])

    def test_push(self) -> None:
        with mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(0)]):
            self.assertTrue(S.push(say=lambda _: None))
        said = []
        with mock.patch.object(S.subprocess, "run", side_effect=[Done(1)]):
            self.assertFalse(S.push(say=said.append))
        self.assertIn("not pushed", said[0])

    def test_main(self) -> None:
        with mock.patch.object(S, "staged", return_value=[]):
            self.assertEqual(S.main(["-m", "x"]), 1)
        with mock.patch.object(S, "staged", return_value=["plugins/TradeDrill/A.cs"]), \
                mock.patch.object(S, "run_all", return_value=True) as ra, mock.patch.object(S, "push", return_value=True):
            self.assertEqual(S.main(["-m", "x", "--deploy"]), 0)
            self.assertEqual(list(ra.call_args[0][0]), ["commit", "e2e-trade"])
            self.assertEqual(S.main(["-m", "x", "--drill", "peeks"]), 0)
            self.assertEqual(list(ra.call_args[0][0]), ["commit", "e2e-peeks"])
        with mock.patch.object(S, "staged", return_value=["a.py"]), mock.patch.object(S, "run_all", return_value=False):
            self.assertEqual(S.main(["-m", "x"]), 1)

    def test_staged(self) -> None:
        with mock.patch.object(S.subprocess, "run", return_value=Done(0, "a.py\nb.py\n")):
            self.assertEqual(S.staged(), ["a.py", "b.py"])
