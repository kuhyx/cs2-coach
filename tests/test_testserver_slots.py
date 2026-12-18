"""coach.testserver slots: test servers side by side, each e2e on its own (kuhy, 2026-12-18:
"make it be able to take any number of e2e runs in parallel")."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekserver, serverdrills, sessionreview as S, testserver as T


class SlotTest(unittest.TestCase):
    def test_slot_0_keeps_the_names_from_before_the_slots(self) -> None:
        s = T.FIRST
        self.assertEqual((s.name, s.tree, s.port, s.tv_port, s.unit, s.lock),
                         (T.INSTALL_TREE, T.TREE, T.PORT, T.TV_PORT, T.UNIT, T.LOCK))

    def test_slot_n_has_its_own_everything(self) -> None:
        s = T.Slot(2)
        self.assertEqual((s.name, s.tree, s.port, s.tv_port, s.unit, s.lock),
                         ("test2", "cs2-server-test2", T.PORT + 20, T.TV_PORT + 20,
                          "cs2-coach-peekserver-test2.service", "e2e-test2.lock"))

    def test_ports_never_clash_for_any_slot(self) -> None:
        n = 40
        ports = [p for i in range(n) for p in (T.Slot(i).port, T.Slot(i).tv_port)]
        self.assertEqual(len(set(ports)), 2 * n)
        self.assertFalse(set(ports) & {peekserver.PORT, peekserver.TV_PORT, *range(27031, 27038)})  # live, Steam
        self.assertEqual((T.Slot(8).port, T.Slot(8).tv_port), (27205, 27110))

    def test_count_from_the_environment(self) -> None:
        reviews = [{"review": {"drill_changes": [{}] * k}} for k in (2, 9, 8)]
        with mock.patch.object(S, "load", return_value=reviews), mock.patch.dict(os.environ):
            os.environ.pop("CS2COACH_TEST_SLOTS", None)
            self.assertEqual(T.count(), 9)  # the most ideas one review had
            for env, want in (("7", 7), ("0", 1), ("many", 9)):
                os.environ["CS2COACH_TEST_SLOTS"] = env
                self.assertEqual(T.count(), want, env)
        with mock.patch.object(S, "load", return_value=[]), mock.patch.dict(os.environ):
            os.environ.pop("CS2COACH_TEST_SLOTS", None)
            self.assertEqual(T.count(), 1)

    def test_slot_root_build_running_patches(self) -> None:
        s = T.Slot(1)
        with mock.patch.object(serverdrills, "server_home", lambda: Path("/h")):
            self.assertEqual(T.root(s), Path("/h/cs2-server-test1"))
            got = {name: value for _, name, value in T.patches(s)}
        self.assertEqual((got["TREE"], got["PORT"], got["TV_PORT"], got["UNIT"]), (s.tree, s.port, s.tv_port, s.unit))
        with mock.patch.object(peekserver, "_active", return_value=False) as active:
            self.assertFalse(got["running"]())
        active.assert_called_once_with(s.unit)
        with mock.patch.object(T.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
            T.build([], "PeekReplay", slot=s)
            self.assertEqual(run.call_args[1]["env"]["CS2COACH_SERVER_TREE"], "test1")
            T.build([], "PeekReplay", live=True, slot=s)  # the deploy: the DLL slot 1 ran
            self.assertEqual(run.call_args[1]["env"]["CS2COACH_TESTED_IN"], "test1")


class SyncSlotTest(unittest.TestCase):
    def test_each_slot_copies_and_rebuilds_only_its_own(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(serverdrills, "server_home", lambda: Path(tmp)):
            home = Path(tmp)
            (home / "cs2-server" / "game" / "bin").mkdir(parents=True)
            (home / "cs2-server" / "game" / "bin" / "cs2").write_text("x")
            (home / "versions").mkdir()
            for f in ("plugin-test-PeekReplay", "plugin-test1-PeekReplay", "plugin-test2-PeekReplay"):
                (home / "versions" / f).write_text("x")
            self.assertTrue(T.sync(lambda s: None, slot=T.Slot(1)))
            self.assertTrue((home / "cs2-server-test1" / "game" / "bin" / "cs2").exists())
            self.assertFalse((home / "cs2-server-test").exists())
            left = sorted(p.name for p in (home / "versions").iterdir())
        self.assertEqual(left, ["plugin-test-PeekReplay", "plugin-test2-PeekReplay"])


class ClaimSlotsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for p in (mock.patch.object(serverdrills, "server_home", lambda: self.home),
                  mock.patch.object(T, "count", return_value=3),
                  mock.patch.object(T, "others", return_value=True)):  # a lockless e2e: slot 0 only
            p.start()
            self.addCleanup(p.stop)
        self.said: list[str] = []

    def hold(self, n: int):
        f = (self.home / T.Slot(n).lock).open("a")
        T.fcntl.flock(f, T.fcntl.LOCK_EX)
        self.addCleanup(f.close)
        return f

    def test_runs_side_by_side_on_free_slots(self) -> None:
        self.hold(0)
        with T.claimed(self.said.append) as a, T.claimed(self.said.append) as b:
            self.assertEqual((a, b), (T.Slot(1), T.Slot(2)))
            self.assertTrue(T._holds(str(os.getpid()), self.home / T.LOCK))  # others() knows them
        self.assertEqual(self.said, ["test server 1: cs2-server-test1, port 27135",
                                     "test server 2: cs2-server-test2, port 27145"])
        with T.claimed(self.said.append) as again:  # freed
            self.assertEqual(again, T.Slot(1))

    def test_waits_while_every_slot_has_an_e2e(self) -> None:
        held = [self.hold(n) for n in range(3)]
        with mock.patch.object(T.time, "sleep", side_effect=lambda s: held[2].close()) as sleep, \
                T.claimed(self.said.append, poll=0.5) as slot:
            self.assertEqual(slot, T.Slot(2))
        sleep.assert_called_once_with(0.5)
        self.assertEqual(self.said[0], "waiting: all 3 test servers have an e2e")


if __name__ == "__main__":
    unittest.main()
