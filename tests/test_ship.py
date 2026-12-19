"""tools/ship.py: the commit and its e2e at the same time, then the push; a deploy under its plugin's lock."""
from __future__ import annotations

import importlib.util
import tempfile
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
        self.assertEqual(S.drills_touched(["plugins/PeekReplay/FirstStop.cs"]), ["peeks", "trade"])  # TradeDrill links it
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
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "logdir", return_value=Path(d)), \
                mock.patch.object(S.subprocess, "Popen", side_effect=[Done(0), Done(1)]) as po:
            ok = S.run_all({"a": ["true"], "b": ["false"]}, say=said.append)
            self.assertTrue((Path(d) / "b.log").exists())
        self.assertFalse(ok)
        self.assertEqual(po.call_count, 2)
        self.assertEqual(said[0], "a: passed")
        self.assertIn("FAILED (1)", said[1])
        self.assertIn(f"{d}/b.log", said[1])

    def test_git_and_logdir(self) -> None:
        with mock.patch.object(S.subprocess, "run", return_value=Done(0, " x \n")):
            self.assertEqual(S.git("a"), "x")
        with mock.patch.object(S.subprocess, "run", return_value=Done(1, "x")):
            self.assertEqual(S.git("a"), "")
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "git", return_value=d):
            self.assertEqual(S.logdir(), Path(d) / "ship")
            self.assertTrue((Path(d) / "ship").is_dir())

    def test_push_cmd_goes_to_the_upstream(self) -> None:
        with mock.patch.object(S, "git", return_value="origin/main"):
            self.assertEqual(S.push_cmd(), ["git", "push", "-q", "origin", "HEAD:main"])
        with mock.patch.object(S, "git", return_value=""):
            self.assertEqual(S.push_cmd(), ["git", "push", "-q"])

    def test_push(self) -> None:
        with mock.patch.object(S, "push_cmd", return_value=["git", "push"]), \
                mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(0)]) as run:
            self.assertTrue(S.push(say=lambda _: None))
            self.assertEqual(run.call_args_list[1][0][0], ["git", "push"])
        said = []
        with mock.patch.object(S.subprocess, "run", side_effect=[Done(1)]):
            self.assertFalse(S.push(say=said.append))
        self.assertIn("not pushed", said[0])
        with mock.patch.object(S, "push_cmd", return_value=["git", "push"]), \
                mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(1)]):
            self.assertFalse(S.push(say=said.append))
        self.assertEqual(said[-1], "git push failed: not pushed")

    def test_plugins_of_the_drills(self) -> None:
        self.assertEqual(S.plugins(["trade", "nades", "smokes", "nope"]), ["NadeDrill", "TradeDrill"])

    def test_deploy_lock_waits_for_the_other_ship(self) -> None:
        said = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "git", return_value=d):
            with S.deploy_lock("TradeDrill", say=said.append):
                self.assertTrue((Path(d) / "ship-locks" / "TradeDrill.lock").exists())
            self.assertEqual(said, [])
            with mock.patch.object(S.fcntl, "flock", side_effect=[BlockingIOError, None]) as fl, \
                    S.deploy_lock("TradeDrill", say=said.append):
                self.assertEqual(fl.call_args[0][1], S.fcntl.LOCK_EX)
        self.assertEqual(said, ["waiting: another ship is deploying TradeDrill"])

    def test_behind(self) -> None:
        for code, want in ((1, True), (0, False), (128, False)):
            with mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(code)]) as run:
                self.assertEqual(S.behind(), want)
            self.assertEqual(run.call_args_list[1][0][0][:3], ["git", "merge-base", "--is-ancestor"])

    def test_ship_without_a_deploy_or_an_e2e_takes_no_lock(self) -> None:
        with mock.patch.object(S, "run_all", return_value=True) as ra, mock.patch.object(S, "push", return_value=True), \
                mock.patch.object(S, "deploy_lock") as lock:
            self.assertTrue(S.ship({"commit": ["c"], "e2e-trade": ["e"]}, deploy=False))
            self.assertTrue(S.ship({"commit": ["c"]}, deploy=True))
        lock.assert_not_called()
        self.assertEqual(ra.call_count, 2)

    def test_ship_deploys_under_the_lock_on_an_up_to_date_branch(self) -> None:
        held, said = [], []

        @S.contextmanager
        def lock(plugin, say=print):
            held.append(plugin)
            yield

        cmds = {"commit": ["c"], "e2e-trade": ["e"], "e2e-smokes": ["e"]}
        with mock.patch.object(S, "deploy_lock", lock), mock.patch.object(S, "push", return_value=True) as push, \
                mock.patch.object(S, "behind", return_value=False), \
                mock.patch.object(S, "run_all", return_value=True) as ra:
            self.assertTrue(S.ship(cmds, deploy=True, say=said.append))
        self.assertEqual(held, ["NadeDrill", "TradeDrill"])
        self.assertEqual([list(c[0][0]) for c in ra.call_args_list], [list(cmds)])  # all at once
        push.assert_called_once()

    def test_ship_behind_commits_and_rebases_before_the_e2e(self) -> None:
        said = []
        cmds = {"commit": ["c"], "e2e-trade": ["e"]}
        with mock.patch.object(S, "deploy_lock", lambda p, say=print: S.ExitStack()), \
                mock.patch.object(S, "behind", return_value=True), mock.patch.object(S, "rebase", return_value=True), \
                mock.patch.object(S, "push", return_value=True), mock.patch.object(S, "run_all", return_value=True) as ra:
            self.assertTrue(S.ship(cmds, deploy=True, say=said.append))
        self.assertEqual([list(c[0][0]) for c in ra.call_args_list], [["commit"], ["e2e-trade"]])
        self.assertIn("rebase first", said[0])
        with mock.patch.object(S, "deploy_lock", lambda p, say=print: S.ExitStack()), \
                mock.patch.object(S, "behind", return_value=True), mock.patch.object(S, "rebase", return_value=False), \
                mock.patch.object(S, "run_all", return_value=True) as ra:
            self.assertFalse(S.ship(cmds, deploy=True, say=said.append))
        self.assertEqual(ra.call_count, 1)  # no e2e on a failed rebase

    def test_rebase(self) -> None:
        said = []
        with mock.patch.object(S.subprocess, "run", return_value=Done(0)):
            self.assertTrue(S.rebase(say=said.append))
        with mock.patch.object(S.subprocess, "run", return_value=Done(1)):
            self.assertFalse(S.rebase(say=said.append))
        self.assertEqual(said, ["git pull --rebase -q failed: not pushed"])

    def test_main(self) -> None:
        with mock.patch.object(S, "staged", return_value=[]):
            self.assertEqual(S.main(["-m", "x"]), 1)
        with mock.patch.object(S, "staged", return_value=["plugins/TradeDrill/A.cs"]), \
                mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--deploy"]), 0)
            self.assertEqual((list(sh.call_args[0][0]), sh.call_args[0][1]), (["commit", "e2e-trade"], True))
            self.assertEqual(S.main(["-m", "x", "--drill", "peeks"]), 0)
            self.assertEqual((list(sh.call_args[0][0]), sh.call_args[0][1]), (["commit", "e2e-peeks"], False))
        with mock.patch.object(S, "staged", return_value=["a.py"]), mock.patch.object(S, "ship", return_value=False):
            self.assertEqual(S.main(["-m", "x"]), 1)
        with mock.patch.object(S, "staged", return_value=[]), mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--empty"]), 0)
            self.assertEqual(sh.call_args[0], ({"commit": ["git", "commit", "-q", "-m", "x", "--allow-empty"]}, False))
            sh.return_value = False
            self.assertEqual(S.main(["-m", "x", "--empty"]), 1)

    def test_staged(self) -> None:
        with mock.patch.object(S.subprocess, "run", return_value=Done(0, "a.py\nb.py\n")):
            self.assertEqual(S.staged(), ["a.py", "b.py"])
