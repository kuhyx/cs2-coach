"""coach.testserver: the bot e2e's own copy of the drill server, on a fake tree in a temp dir."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekserver, serverdrills, testserver as T


class TreeTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        p = mock.patch.object(serverdrills, "server_home", lambda: self.home)
        p.start()
        self.addCleanup(p.stop)
        self.live = self.home / "cs2-server"
        csgo = self.live / "game" / "csgo"
        self.files = {
            "game/bin/linuxsteamrt64/cs2": T.LINK_MIN,           # big: a hard link
            "game/csgo/pak01_000.vpk": T.LINK_MIN + 1,
            "game/csgo/gameinfo.gi": 10,                          # small: a copy
            "game/csgo/addons/counterstrikesharp/plugins/XhairReplay/XhairReplay.dll": T.LINK_MIN,  # addons: copied
            "game/csgo/xhairreplay/session.json": 5,              # his drill data: left out
            "game/csgo/logs/l.txt": 5,
            "game/csgo/cs2coach_x.dem": 5,
            "game/csgo/addons/metamod/console.log": 5,
            "steamapps/appmanifest_730.acf": 0,
        }
        for rel, size in self.files.items():
            (self.live / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.live / rel).write_bytes(b"x" * size)
        (self.live / "steamapps" / "appmanifest_730.acf").write_text('"buildid"  "42"')
        (self.live / "game" / "bin" / "linuxsteamrt64" / "cs2-peeksrv").symlink_to("cs2")
        (csgo / "maps").mkdir()
        (csgo / "maplink").symlink_to("maps")
        (self.home / "versions").mkdir()
        (self.home / "versions" / "css").write_text("1.0.381")

    def test_roots_and_stamp(self) -> None:
        self.assertEqual((T.live(), T.root()), (self.live, self.home / "cs2-server-test"))
        self.assertEqual(T.stamp(), "42 - 1.0.381")
        self.assertEqual(T.stamp(self.home / "nowhere"), "- - 1.0.381")

    def test_sync_copies_links_and_leaves_his_data_out(self) -> None:
        said: list[str] = []
        (self.home / "versions" / "plugin-test-XhairReplay").write_text("old")
        (self.home / "versions" / "plugin-XhairReplay").write_text("live")
        self.assertTrue(T.sync(said.append))
        dst = T.root()
        self.assertIn("copying", said[0])
        big, small = dst / "game/csgo/pak01_000.vpk", dst / "game/csgo/gameinfo.gi"
        self.assertTrue(os.path.samefile(big, self.live / "game/csgo/pak01_000.vpk"))
        self.assertFalse(os.path.samefile(small, self.live / "game/csgo/gameinfo.gi"))
        dll = "game/csgo/addons/counterstrikesharp/plugins/XhairReplay/XhairReplay.dll"
        self.assertFalse(os.path.samefile(dst / dll, self.live / dll))
        for gone in ("game/csgo/xhairreplay", "game/csgo/logs", "game/csgo/cs2coach_x.dem",
                     "game/csgo/addons/metamod/console.log"):
            self.assertFalse((dst / gone).exists(), gone)
        self.assertEqual(os.readlink(dst / "game/bin/linuxsteamrt64/cs2-peeksrv"), "cs2")
        self.assertEqual(os.readlink(dst / "game/csgo/maplink"), "maps")
        self.assertTrue(T.current())
        # the copy's plugins are the live ones: the test builds its own again
        self.assertEqual(sorted(p.name for p in (self.home / "versions").iterdir()), ["css", "plugin-XhairReplay"])
        said.clear()
        self.assertTrue(T.sync(said.append))
        self.assertEqual(said, [])  # current: nothing to do

    def test_sync_again_after_a_server_update(self) -> None:
        T.sync(lambda s: None)
        (T.root() / "game/csgo/stale.txt").write_text("x")
        (self.home / "versions" / "css").write_text("1.0.400")
        self.assertFalse(T.current())
        T.sync(lambda s: None)
        self.assertFalse((T.root() / "game/csgo/stale.txt").exists())
        self.assertFalse(T.root().with_name("cs2-server-test.tmp").exists())

    def test_no_live_server(self) -> None:
        said: list[str] = []
        with mock.patch.object(serverdrills, "TREE", "none"):
            self.assertFalse(T.sync(said.append))
        self.assertIn("install.sh", said[0])

    def test_no_plugins_folder(self) -> None:
        self.assertEqual(T._data_dirs(self.home / "nowhere"), set())


class BuildTest(unittest.TestCase):
    def test_build_test_tree_or_live(self) -> None:
        with mock.patch.object(T.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(T.build(["nice"], "XhairReplay"))
            self.assertEqual(run.call_args[0][0], ["nice", str(peekserver.INSTALL), "--plugin", "XhairReplay"])
            self.assertEqual(run.call_args[1]["env"]["CS2COACH_SERVER_TREE"], "test")
            run.return_value = mock.Mock(returncode=1)
            self.assertFalse(T.build([], "XhairReplay", live=True))
            self.assertNotIn("CS2COACH_SERVER_TREE", run.call_args[1]["env"])

    def test_running_is_the_test_unit(self) -> None:
        with mock.patch.object(peekserver, "_active", return_value=True) as active:
            self.assertTrue(T.running())
        active.assert_called_once_with(T.UNIT)

    def test_patches_point_the_coach_at_the_test_server(self) -> None:
        with mock.patch.multiple(T.serverdrills, server_home=lambda: Path("/h")):
            got = {name: value for _, name, value in T.patches()}
        self.assertEqual((got["TREE"], got["PORT"], got["TV_PORT"], got["UNIT"]), (T.TREE, T.PORT, T.TV_PORT, T.UNIT))
        self.assertIs(got["running"], T.running)
        self.assertLess(got["CLEARED_GRACE"], 1)
        self.assertNotEqual((T.PORT, T.TV_PORT), (peekserver.PORT, peekserver.TV_PORT))
        with mock.patch.object(serverdrills, "TREE", T.TREE), mock.patch.object(peekserver, "PORT", T.PORT), \
                mock.patch.object(peekserver, "TV_PORT", T.TV_PORT):
            a = peekserver.args("de_dust2")
            self.assertEqual(serverdrills.folder("xhair").parts[-4:], ("cs2-server-test", "game", "csgo", "xhairreplay"))
        self.assertEqual(a[a.index("-port") + 1], str(T.PORT))
        self.assertEqual(a[a.index("+tv_port") + 1], str(T.TV_PORT))


class ClaimTest(unittest.TestCase):
    """One e2e at a time on the test server (coach.testserver.claimed)."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        p = mock.patch.object(serverdrills, "server_home", lambda: self.home)
        p.start()
        self.addCleanup(p.stop)
        self.said: list[str] = []

    def test_free_server_no_wait(self) -> None:
        with mock.patch.object(T, "others", return_value=False), T.claimed(self.said.append):
            self.assertTrue((self.home / T.LOCK).exists())
        self.assertEqual(self.said, [])

    def test_waits_for_the_e2e_holding_the_lock(self) -> None:
        held = (self.home / T.LOCK).open("a")
        T.fcntl.flock(held, T.fcntl.LOCK_EX)
        real = T.fcntl.flock

        def flock(f, op):  # the other e2e ends while this one waits
            if not op & T.fcntl.LOCK_NB:
                held.close()
            return real(f, op)
        with mock.patch.object(T.fcntl, "flock", flock), mock.patch.object(T, "others", return_value=False), \
                T.claimed(self.said.append):
            pass
        self.assertEqual(self.said, ["waiting: another e2e has the test server"])

    def test_waits_while_a_lockless_e2e_runs(self) -> None:
        up = iter([True, True, True, False])
        with mock.patch.object(T, "others", lambda: next(up)), mock.patch.object(T.time, "sleep") as sleep, \
                T.claimed(self.said.append, poll=0.5):
            pass
        self.assertEqual(self.said, ["waiting: an e2e without the lock is running"])
        sleep.assert_called_with(0.5)

    def test_gives_up_waiting_after_wait_s(self) -> None:
        with mock.patch.object(T, "others", return_value=True), \
                mock.patch.object(T.time, "time", side_effect=[0.0, 1.0, 11.0]), mock.patch.object(T.time, "sleep"), \
                T.claimed(self.said.append, wait=10.0):
            pass

    def test_others_are_lockless_e2e_processes_not_this_one(self) -> None:
        me = str(os.getpid())
        with mock.patch.object(T.subprocess, "run", return_value=mock.Mock(stdout=f"{me}\n")) as run, \
                mock.patch.object(T, "_holds", side_effect=lambda pid, lock: pid == "4343") as holds, \
                mock.patch.object(T, "_python", side_effect=lambda pid: pid != "4444"):
            self.assertFalse(T.others())
            run.return_value = mock.Mock(stdout=f"{me}\n4343\n")  # waits for the lock or has it
            self.assertFalse(T.others())
            run.return_value = mock.Mock(stdout=f"{me}\n4444\n")  # uv run, timeout: not the e2e itself
            self.assertFalse(T.others())
            run.return_value = mock.Mock(stdout=f"{me}\n4242\n")  # an e2e from before the lock
            self.assertTrue(T.others())
        self.assertEqual(run.call_args[0][0], ["pgrep", "-f", T.E2E])
        self.assertEqual(holds.call_args[0], ("4242", self.home / T.LOCK))

    def test_python_is_the_interpreter_not_a_wrapper(self) -> None:
        with mock.patch.object(T.Path, "read_text", return_value="python\n"):
            self.assertTrue(T._python("1"))
        self.assertFalse(T._python("999999999"))  # gone
        with mock.patch.object(T.Path, "read_text", return_value="uv\n"):
            self.assertFalse(T._python("1"))

    def test_holds_reads_the_process_open_files(self) -> None:
        lock = self.home / T.LOCK
        with lock.open("a"):
            self.assertTrue(T._holds(str(os.getpid()), lock))
        self.assertFalse(T._holds(str(os.getpid()), lock))
        self.assertFalse(T._holds("999999999", lock))  # gone
        with lock.open("a"), mock.patch.object(T.os, "readlink", side_effect=OSError):  # an fd closed meanwhile
            self.assertFalse(T._holds(str(os.getpid()), lock))

if __name__ == "__main__":
    unittest.main()
