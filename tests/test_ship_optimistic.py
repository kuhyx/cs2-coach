"""tools/ship.py --deploy: the commit and e2e unlocked, then under the plugins' locks the deploy of the DLL the
e2e passed and the push, or (the upstream changed a plugin meanwhile) the rebase and the e2e again of the drills
whose plugin moved, the others deployed from their tested build."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("ship_optimistic", REPO / "tools" / "ship.py")
S = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(S)

CMDS = {"commit": ["git", "commit", "-q", "-m", "--deploy"], "e2e-trade": ["e2e", "--drill", "trade", "--deploy"],
        "e2e-nades": ["e2e", "--drill", "nades", "--deploy"]}


class Done:
    def __init__(self, code: int = 0) -> None:
        self.returncode = code


class OptimisticTest(unittest.TestCase):
    def setUp(self) -> None:
        self.events: list = []

        @contextmanager
        def lock(plugin, say=print):
            self.events.append(("lock", plugin))
            yield
            self.events.append(("unlock", plugin))

        def run_all(cmds, say=print):
            self.events.append(("run", {k: list(v) for k, v in cmds.items()}))
            return self.results.pop(0)

        self.results = [True, True]
        p = mock.patch.object(S, "UNLOCKED_RERUNS", 0)  # the rerun under the locks; the unlocked one has its own tests
        p.start()
        self.addCleanup(p.stop)
        for name, new in (("deploy_lock", lock), ("run_all", run_all)):
            p = mock.patch.object(S, name, new)
            p.start()
            self.addCleanup(p.stop)

    def ship(self, moved, deploy_ok=True, rebase_ok=(True, True), push_ok=True) -> tuple[bool, list[str]]:
        said: list[str] = []
        rebases = list(rebase_ok)
        with mock.patch.object(S, "moved", side_effect=lambda d, t: self.events.append(("moved", d, t)) or moved), \
                mock.patch.object(S, "git", return_value="abc"), \
                mock.patch.object(S, "coverage", return_value={"coverage": ["cov"]}), \
                mock.patch.object(S, "deploy_tested", side_effect=lambda d, say: self.events.append(("deploy", d)) or deploy_ok), \
                mock.patch.object(S, "rebase", side_effect=lambda say: self.events.append(("rebase",)) or rebases.pop(0)), \
                mock.patch.object(S, "push", side_effect=lambda say: self.events.append(("push",)) or push_ok):
            return S.ship(CMDS, deploy=True, say=said.append), said

    def test_the_e2e_runs_unlocked_and_the_lock_spans_the_deploy_and_the_push(self) -> None:
        self.results = [True, True]
        ok, said = self.ship(moved=[])
        self.assertTrue(ok)
        first = self.events[0]
        self.assertEqual(first[0], "run")
        self.assertEqual(list(first[1]), ["commit", "e2e-trade", "e2e-nades"])  # all at once, before any lock
        self.assertEqual(first[1]["commit"], CMDS["commit"])  # a message "--deploy" is kept
        self.assertNotIn("--deploy", first[1]["e2e-trade"] + first[1]["e2e-nades"])
        self.assertEqual(self.events[1:], [("rebase",), ("run", {"coverage": ["cov"]}),  # the push's, unlocked
                                           ("lock", "NadeDrill"), ("lock", "TradeDrill"),
                                           ("moved", ["trade", "nades"], "abc"),  # since the tested HEAD's base
                                           ("deploy", ["trade", "nades"]), ("push",),
                                           ("unlock", "TradeDrill"), ("unlock", "NadeDrill")])
        self.assertRegex(said[-1], r"^deploy lock held \d+ s$")

    def test_a_failed_commit_e2e_rebase_or_coverage_takes_no_lock(self) -> None:
        self.results = [False]
        self.assertFalse(self.ship(moved=[])[0])
        self.assertEqual([e[0] for e in self.events], ["run"])
        self.events.clear()
        self.results = [True]
        self.assertFalse(self.ship(moved=[], rebase_ok=(False,))[0])
        self.assertEqual([e[0] for e in self.events], ["run", "rebase"])
        self.events.clear()
        self.results = [True, False]
        self.assertFalse(self.ship(moved=[])[0])
        self.assertEqual([e[0] for e in self.events], ["run", "rebase", "run"])

    def test_a_failed_deploy_is_not_pushed(self) -> None:
        ok, _ = self.ship(moved=[], deploy_ok=False)
        self.assertFalse(ok)
        self.assertNotIn(("push",), self.events)

    def test_an_upstream_that_changed_the_plugin_rebases_and_runs_the_e2e_again_under_the_lock(self) -> None:
        self.results = [True, True, True]
        ok, said = self.ship(moved=["TradeDrill"])
        self.assertTrue(ok)
        names = [e[0] for e in self.events]
        self.assertEqual(names, ["run", "rebase", "run", "lock", "lock", "moved", "rebase", "run", "deploy", "push", "unlock", "unlock"])
        again = self.events[7][1]
        self.assertEqual(again, {"e2e-trade": CMDS["e2e-trade"], "coverage": ["cov"]})  # with --deploy now, the rebased tree
        self.assertNotIn("commit", again)  # made before
        self.assertEqual(self.events[8], ("deploy", ["nades"]))  # its plugin did not move: the build its e2e passed
        self.assertIn("changed TradeDrill since", said[0])
        self.assertIn("again of trade only, nades from their tested build", said[0])
        self.events.clear()
        self.results = [True, True]
        ok, said = self.ship(moved=["TradeDrill"], rebase_ok=(True, False))
        self.assertFalse(ok)
        self.assertEqual([e[0] for e in self.events], ["run", "rebase", "run", "lock", "lock", "moved", "rebase", "unlock", "unlock"])
        self.assertIn("deploy lock held", said[-1])

    def test_a_drillcore_ship_one_plugin_overtook_reruns_that_drill_alone(self) -> None:
        drills = S.plugin_drills(["plugins/DrillCore/Keep.cs"])
        self.assertGreater(len(drills), 5)
        cmds = {"commit": CMDS["commit"]} | {f"e2e-{d}": ["e2e", "--drill", d, "--deploy"] for d in drills}
        self.results = [True, True, True]
        said: list[str] = []
        with mock.patch.object(S, "moved", return_value=["NadeDrill"]), mock.patch.object(S, "git", return_value="abc"), \
                mock.patch.object(S, "coverage", return_value={}), mock.patch.object(S, "rebase", return_value=True), \
                mock.patch.object(S, "deploy_tested", side_effect=lambda d, say: self.events.append(("deploy", d)) or True), \
                mock.patch.object(S, "push", side_effect=lambda say: self.events.append(("push",)) or True):
            self.assertTrue(S.ship(cmds, deploy=True, say=said.append))
        runs = [e[1] for e in self.events if e[0] == "run"]
        self.assertEqual(runs[2], {"e2e-nades": cmds["e2e-nades"]})  # 1 e2e under the locks, not all of them
        self.assertEqual(self.events[-len(S.plugins(drills)) - 2:-len(S.plugins(drills))],
                         [("deploy", [d for d in drills if d != "nades"]), ("push",)])
        self.assertEqual(sum(e[0] == "lock" for e in self.events), len(S.plugins(drills)))  # every lock, sorted
        self.assertEqual([e[1] for e in self.events if e[0] == "lock"], S.plugins(drills))

    def test_every_plugin_moved_reruns_every_e2e_and_a_failed_rerun_deploys_and_pushes_nothing(self) -> None:
        self.results = [True, True, True]
        ok, said = self.ship(moved=["NadeDrill", "TradeDrill"])
        self.assertTrue(ok)
        self.assertEqual(list(self.events[7][1]), ["e2e-trade", "e2e-nades", "coverage"])
        self.assertEqual(self.events[8], ("deploy", []))
        self.assertTrue(said[0].endswith("again of trade, nades only"))
        self.events.clear()
        self.results = [True, True, False]
        ok, _ = self.ship(moved=["TradeDrill"])
        self.assertFalse(ok)
        self.assertEqual([e[0] for e in self.events][-3:], ["run", "unlock", "unlock"])

    def rounds(self, answers) -> tuple[bool, list[str]]:
        """A ship with one unlocked rerun; `answers`: moved()'s, in turn; HEAD: r0, r1, ..."""
        said: list[str] = []
        heads = iter(range(9))
        answers = list(answers)
        with mock.patch.object(S, "UNLOCKED_RERUNS", 1), mock.patch.object(S, "git", side_effect=lambda *a: f"r{next(heads)}"), \
                mock.patch.object(S, "moved", side_effect=lambda d, t: self.events.append(("moved", d, t)) or answers.pop(0)), \
                mock.patch.object(S, "coverage", return_value={}), mock.patch.object(S, "rebase", return_value=True), \
                mock.patch.object(S, "deploy_tested", side_effect=lambda d, say: self.events.append(("deploy", d)) or True), \
                mock.patch.object(S, "push", side_effect=lambda say: self.events.append(("push",)) or True):
            return S.ship(CMDS, deploy=True, say=said.append), said

    def test_a_moved_plugin_is_tested_again_with_the_locks_free(self) -> None:
        self.results = [True, True, True]
        ok, said = self.rounds([["TradeDrill"], [], []])
        self.assertTrue(ok)
        names = [e[0] for e in self.events]
        self.assertEqual(names, ["run", "run", "lock", "lock", "moved", "unlock", "unlock", "run",
                                 "lock", "lock", "moved", "moved", "deploy", "push", "unlock", "unlock"])
        self.assertEqual(self.events[7][1], {"e2e-trade": ["e2e", "--drill", "trade"]})  # no --deploy: no lock held
        self.assertEqual([e[1:] for e in self.events if e[0] == "moved"],  # each drill since its own e2e's base
                         [(["trade", "nades"], "r0"), (["trade"], "r1"), (["nades"], "r0")])
        self.assertEqual(self.events[12], ("deploy", ["trade", "nades"]))  # both from the builds their e2e passed
        self.assertIn("unlocked the e2e again of trade only", said[0])

    def test_a_plugin_that_moves_again_is_tested_under_the_locks(self) -> None:
        self.results = [True, True, True, True]
        ok, said = self.rounds([["TradeDrill"], ["TradeDrill"], []])
        self.assertTrue(ok)
        self.assertEqual([e[0] for e in self.events][-7:], ["moved", "moved", "run", "deploy", "push", "unlock", "unlock"])
        self.assertEqual(self.events[-5][1], {"e2e-trade": CMDS["e2e-trade"]})  # with --deploy, locks held
        self.assertTrue(any("under the lock the e2e again of trade only" in s for s in said))

    def test_a_failed_unlocked_rerun_deploys_and_pushes_nothing(self) -> None:
        self.results = [True, True, False]
        ok, _ = self.rounds([["TradeDrill"]])
        self.assertFalse(ok)
        self.assertEqual([e[0] for e in self.events][-2:], ["unlock", "run"])
        self.events.clear()
        self.results = [True, True]
        with mock.patch.object(S, "UNLOCKED_RERUNS", 1), mock.patch.object(S, "git", return_value="abc"), \
                mock.patch.object(S, "moved", return_value=["TradeDrill"]), mock.patch.object(S, "coverage", return_value={}), \
                mock.patch.object(S, "rebase", side_effect=[True, False]):
            self.assertFalse(S.ship(CMDS, deploy=True, say=lambda s: None))
        self.assertEqual([e[0] for e in self.events][-1], "unlock")

    def test_coverage_only_for_a_tree_that_has_not_passed(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "coverage-passed"
            f.write_text("t1\nt2\n")
            with mock.patch.object(S, "git", side_effect=lambda *a: str(f) if "--git-path" in a else "t2"):
                self.assertEqual(S.coverage(), {})
            with mock.patch.object(S, "git", side_effect=lambda *a: str(f) if "--git-path" in a else "t3"):
                self.assertEqual(S.coverage(), {"coverage": [str(S.REPO / "tools" / "coverage.sh")]})
            with mock.patch.object(S, "git", return_value=""):  # no record, no HEAD
                self.assertEqual(list(S.coverage()), ["coverage"])

    def test_moved(self) -> None:
        diffs = {"plugins/TradeDrill/A.cs\ncoach/x.py": ["TradeDrill"], "coach/x.py": [],
                 "coach/nadeselfflash.py\ncoach/tradedrill.py": [],  # plugins only: their DLL is the e2e's
                 "plugins/PeekReplay/FirstStop.cs": ["TradeDrill"],  # TradeDrill links it
                 "plugins/DrillCore/Keep.cs": ["NadeDrill", "TradeDrill"], "": []}
        for diff, want in diffs.items():
            with mock.patch.object(S.subprocess, "run", return_value=Done()) as run, \
                    mock.patch.object(S, "git", return_value=diff) as g:
                self.assertEqual(S.moved(["trade", "nades"], "abc"), want, diff)
            self.assertEqual(run.call_args[0][0], ["git", "fetch", "-q"])
            self.assertEqual(g.call_args[0], ("diff", "--name-only", "abc...@{u}"))  # since the tested tree's base

    def test_slot_of_the_e2e_log(self) -> None:
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "logdir", return_value=Path(d)):
            self.assertEqual(S.slot_of("trade").name, "test")  # no log: slot 0
            (Path(d) / "e2e-trade.log").write_text("x\ntest server 3: cs2-server-test3, port 27155\ntest server 9: y\n")
            self.assertEqual(S.slot_of("trade").name, "test3")
            (Path(d) / "e2e-trade.log").write_text("waiting: all 9 test servers have an e2e\ntest server 0: cs2-server-test\n")
            self.assertEqual(S.slot_of("trade").name, "test")

    def test_deploy_tested(self) -> None:
        said: list[str] = []
        slots = {"trade": S.testserver.Slot(2), "nades": S.testserver.Slot(0), "smokes": S.testserver.Slot(5)}
        with mock.patch.object(S, "slot_of", side_effect=slots.get), \
                mock.patch.object(S.testserver, "build", return_value=True) as b:
            self.assertTrue(S.deploy_tested(["trade", "nades", "smokes"], say=said.append))
        calls = [(c[0][0], c[0][1], c[1]["live"], c[1]["slot"].name) for c in b.call_args_list]
        self.assertEqual(sorted(calls), [(S.BUILD, "NadeDrill", True, "test"), (S.BUILD, "TradeDrill", True, "test2")])
        self.assertEqual(len(said), 2)  # one deploy per plugin (nades and smokes share NadeDrill)
        with mock.patch.object(S, "slot_of", side_effect=slots.get), \
                mock.patch.object(S.testserver, "build", return_value=False) as b:
            self.assertFalse(S.deploy_tested(["trade", "nades"], say=said.append))
        self.assertEqual(b.call_count, 1)
        self.assertIn("keeps its", said[-1])

    def test_build_env_is_the_tested_slot(self) -> None:
        with mock.patch.object(S.testserver.subprocess, "run", return_value=Done()) as run:
            self.assertTrue(S.testserver.build(S.BUILD, "TradeDrill", live=True, slot=S.testserver.Slot(4)))
        self.assertEqual(run.call_args[1]["env"]["CS2COACH_TESTED_IN"], "test4")
        self.assertEqual(run.call_args[0][0][-2:], ["--plugin", "TradeDrill"])


if __name__ == "__main__":
    unittest.main()
