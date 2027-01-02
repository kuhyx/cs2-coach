"""tools/ship.py: the commit and its e2e at the same time, then the push; a deploy under its plugin's lock."""
from __future__ import annotations

import importlib.util
import sys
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
    def setUp(self) -> None:
        p = mock.patch.object(S.shippassed, "tree", return_value=None)  # its own tests: test_shippassed.py
        p.start()
        self.addCleanup(p.stop)

    def test_drills_touched(self) -> None:
        self.assertEqual(S.drills_touched(["plugins/TradeDrill/TradeDrill.cs", "coach/x.py", "plugins/README.md"]), ["trade"])
        self.assertEqual(S.drills_touched(["plugins/Nope/A.cs"]), [])
        self.assertEqual(S.drills_touched(["plugins/PeekReplay/FirstStop.cs"]), ["peeks", "trade"])  # TradeDrill links it
        alld = S.drills_touched(["plugins/DrillCore/Keep.cs"])
        self.assertIn("trade", alld)
        self.assertGreater(len(alld), 3)
        with mock.patch.object(S.shipmap, "_was", return_value=""):  # all of it changed, whatever this branch edits
            self.assertEqual(S.drills_touched(["coach/nadeselfflash.py"]), ["nades", "util"])  # d917a44 ran none
        self.assertEqual(S.drills_touched(["coach/tradedrill.py", "plugins/StrafeDrill/A.cs"]), ["strafe", "trade"])
        self.assertEqual(S.drills_touched(["coach/practice.py"]), [])  # the e2e harness's: no drill's
        self.assertIn("spray", alld)  # off the plan, its e2e still plays it on its server (e2e_checks.OFF_PLAN)
        self.assertEqual(S.drills_touched(["plugins/SprayDrill/SprayDrill.cs"]), ["spray"])

    def test_jobs(self) -> None:
        j = S.jobs("msg", ["trade"], deploy=True)
        self.assertEqual(j["commit"], ["git", "commit", "-q", "-m", "msg"])
        self.assertEqual(j["e2e-trade"], [sys.executable, "tools/peekserver/e2e.py", "--drill", "trade", "--deploy"])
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

    def test_run_all_reruns_a_failed_e2e_once(self) -> None:
        said = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "logdir", return_value=Path(d)), \
                mock.patch.object(S.subprocess, "Popen", side_effect=[Done(1), Done(1), Done(0)]) as po:
            ok = S.run_all({"e2e-a": ["x"], "b": ["y"]}, say=said.append)
            self.assertTrue((Path(d) / "e2e-a.first.log").exists())
        self.assertFalse(ok)  # b is no e2e: not rerun, still failed
        self.assertEqual(po.call_count, 3)
        self.assertIn("rerun once: e2e-a", said)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "logdir", return_value=Path(d)), \
                mock.patch.object(S.subprocess, "Popen", side_effect=[Done(1), Done(0)]):
            self.assertTrue(S.run_all({"e2e-a": ["x"]}, say=said.append))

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
                mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(1)] * S.PUSH_TRIES) as run:
            self.assertFalse(S.push(say=said.append))
        self.assertEqual(run.call_count, 2 * S.PUSH_TRIES)  # each try rebases first
        self.assertEqual(said[-2:], [f"git push failed: rebase and push again ({S.PUSH_TRIES}/{S.PUSH_TRIES})",
                                     "git push failed: not pushed"])

    def test_a_push_that_lost_the_race_rebases_and_pushes_again(self) -> None:
        said = []
        with mock.patch.object(S, "push_cmd", return_value=["git", "push"]), \
                mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(1), Done(0), Done(0)]) as run:
            self.assertTrue(S.push(say=said.append))
        self.assertEqual(run.call_count, 4)
        self.assertEqual(said, [f"git push failed: rebase and push again (2/{S.PUSH_TRIES})", "pushed"])
        with mock.patch.object(S, "push_cmd", return_value=["git", "push"]), \
                mock.patch.object(S.subprocess, "run", side_effect=[Done(0), Done(1), Done(1)]):
            self.assertFalse(S.push(say=said.append))  # the second try's rebase failed: no third push
        self.assertEqual(said[-1], "git pull --rebase -q failed: not pushed")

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

    def test_ship_without_a_deploy_or_an_e2e_takes_no_lock(self) -> None:
        with mock.patch.object(S, "run_all", return_value=True) as ra, mock.patch.object(S, "push", return_value=True), \
                mock.patch.object(S, "deploy_lock") as lock:
            self.assertTrue(S.ship({"commit": ["c"], "e2e-trade": ["e"]}, deploy=False))
            self.assertTrue(S.ship({"commit": ["c"]}, deploy=True))
            self.assertTrue(S.ship({}, deploy=True))  # commits made, none touching a plugin: the push alone
        lock.assert_not_called()
        self.assertEqual(ra.call_count, 3)

    def test_rebase(self) -> None:
        said = []
        with mock.patch.object(S.subprocess, "run", return_value=Done(0)):
            self.assertTrue(S.rebase(say=said.append))
        with mock.patch.object(S.subprocess, "run", return_value=Done(1)):
            self.assertFalse(S.rebase(say=said.append))
        self.assertEqual(said, ["git pull --rebase -q failed: not pushed"])

    def test_main(self) -> None:
        with mock.patch.object(S, "staged", return_value=[]), mock.patch.object(S, "unpushed", return_value=(0, [])), \
                mock.patch.object(S, "ship") as sh:
            self.assertEqual(S.main(["-m", "x"]), 1)  # nothing staged, nothing to push: refused
        sh.assert_not_called()
        with mock.patch.object(S, "staged", return_value=["plugins/TradeDrill/A.cs"]), \
                mock.patch.object(S, "unpushed", return_value=(0, [])), mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--deploy"]), 0)
            self.assertEqual((list(sh.call_args[0][0]), sh.call_args[0][1]), (["commit", "e2e-trade"], True))
            self.assertEqual(S.main(["-m", "x", "--drill", "peeks"]), 0)
            self.assertEqual((list(sh.call_args[0][0]), sh.call_args[0][1]), (["commit", "e2e-peeks"], False))
        with mock.patch.object(S, "staged", return_value=["a.py"]), mock.patch.object(S, "unpushed", return_value=(0, [])), \
                mock.patch.object(S, "ship", return_value=False):
            self.assertEqual(S.main(["-m", "x"]), 1)
        with mock.patch.object(S, "staged", return_value=[]), mock.patch.object(S, "unpushed") as up, \
                mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--empty"]), 0)
            up.assert_not_called()
            self.assertEqual(sh.call_args[0], ({"commit": ["git", "commit", "-q", "-m", "x", "--allow-empty"]}, False))
            sh.return_value = False
            self.assertEqual(S.main(["-m", "x", "--empty"]), 1)

    def test_staged(self) -> None:
        with mock.patch.object(S.subprocess, "run", return_value=Done(0, "a.py\nb.py\n")):
            self.assertEqual(S.staged(), ["a.py", "b.py"])

    def test_main_ships_the_commits_made_when_nothing_is_staged(self) -> None:
        said = []
        with mock.patch.object(S, "staged", return_value=[]), mock.patch("builtins.print", side_effect=lambda *a: said.append(" ".join(a))), \
                mock.patch.object(S, "unpushed", return_value=(2, ["plugins/TradeDrill/A.cs", "coach/x.py"])), \
                mock.patch.object(S.shipmsg, "squash", return_value=False), mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--deploy"]), 0)
            cmds, deploy = sh.call_args[0]
            self.assertEqual((list(cmds), deploy), (["e2e-trade"], True))  # no new commit, its plugin's e2e
            self.assertIn("--deploy", cmds["e2e-trade"])
            self.assertIn("2 commit(s) not on the upstream", said[0])
            self.assertEqual(said[1], "e2e: trade")
        with mock.patch.object(S, "staged", return_value=[]), mock.patch("builtins.print", side_effect=lambda *a: said.append(" ".join(a))), \
                mock.patch.object(S, "unpushed", return_value=(1, [])), mock.patch.object(S.shipmsg, "squash", return_value=False), \
                mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x"]), 0)  # an empty commit made by hand: pushed, no e2e
            self.assertEqual(sh.call_args[0], ({}, False))
            self.assertEqual(said[-1], "e2e: no drill touched")
        with mock.patch.object(S, "staged", return_value=["a.py"]), mock.patch.object(S, "unpushed", return_value=(1, ["b.py"])), \
                mock.patch.object(S.shipmsg, "squash") as sq, mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x"]), 0)  # staged: the commit as before, the commits ahead go with it
            self.assertEqual(list(sh.call_args[0][0]), ["commit"])
        sq.assert_not_called()

    def test_main_tests_the_local_commits_plugins_beside_a_staged_change(self) -> None:
        said = []  # flashes 1797770120-3: a NadeDrill commit went out "no drill touched, commit only", no e2e
        with mock.patch.object(S, "staged", return_value=["coach/notes.txt"]), \
                mock.patch("builtins.print", side_effect=lambda *a: said.append(" ".join(a))), \
                mock.patch.object(S, "unpushed", return_value=(1, ["plugins/NadeDrill/A.cs"])), \
                mock.patch.object(S.shipmsg, "squash") as sq, mock.patch.object(S, "ship", return_value=True) as sh:
            self.assertEqual(S.main(["-m", "x", "--deploy"]), 0)
        sq.assert_not_called()  # the staged change is the -m commit, the local one goes with it as it is
        cmds, deploy = sh.call_args[0]
        self.assertEqual((list(cmds), deploy), (["commit", "e2e-nades"], True))
        self.assertEqual(said, ["commit + e2e at once: nades"])

    def test_unpushed(self) -> None:
        with mock.patch.object(S, "git", side_effect=["2", "a.py\nplugins/X/B.cs"]) as g:
            self.assertEqual(S.unpushed(), (2, ["a.py", "plugins/X/B.cs"]))
        self.assertEqual(g.call_args_list[0][0], ("rev-list", "--count", "@{u}..HEAD"))
        with mock.patch.object(S, "git", return_value=""):  # no upstream
            self.assertEqual(S.unpushed(), (0, []))

    def test_jobs_without_the_commit(self) -> None:
        self.assertEqual(list(S.jobs("m", ["trade"], deploy=True, commit=False)), ["e2e-trade"])
