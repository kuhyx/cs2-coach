"""tools/steam_setup.py: Steam shutdown wait, manifest queueing, launch options, restart."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import vdf

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("steam_setup", ROOT / "tools" / "steam_setup.py")
ss = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ss)

SID = "76561197960265729"  # account id 1


def done(code: int) -> mock.Mock:
    return mock.Mock(returncode=code)


class SteamRunningTest(unittest.TestCase):
    def test_pgrep_exact_name(self) -> None:
        with mock.patch.object(ss.subprocess, "run", return_value=done(0)) as run:
            self.assertTrue(ss.steam_running())
        run.assert_called_once_with(["pgrep", "-x", "steam"], capture_output=True)

    def test_falls_back_to_runtime_path(self) -> None:
        with mock.patch.object(ss.subprocess, "run", side_effect=[done(1), done(0)]) as run:
            self.assertTrue(ss.steam_running())
        self.assertEqual(run.call_args.args[0], ["pgrep", "-f", "steamrt64/steam"])

    def test_not_running(self) -> None:
        with mock.patch.object(ss.subprocess, "run", return_value=done(1)):
            self.assertFalse(ss.steam_running())


class ShutdownTest(unittest.TestCase):
    def setUp(self) -> None:
        self.run = mock.patch.object(ss.subprocess, "run").start()
        self.clock = mock.patch.object(ss, "time").start()
        self.addCleanup(mock.patch.stopall)

    def test_not_running_does_nothing(self) -> None:
        with mock.patch.object(ss, "steam_running", return_value=False):
            ss.shutdown()
        self.run.assert_not_called()

    def test_waits_until_stopped(self) -> None:
        with mock.patch.object(ss, "steam_running", side_effect=[True, True, False]):
            ss.shutdown()
        self.run.assert_called_once_with(["steam", "-shutdown"], capture_output=True)
        self.clock.sleep.assert_called_once_with(1)

    def test_gives_up_after_60_s(self) -> None:
        with mock.patch.object(ss, "steam_running", return_value=True), \
                self.assertRaises(SystemExit) as ex:
            ss.shutdown()
        self.assertEqual(str(ex.exception), "Steam did not shut down in 60 s")
        self.assertEqual(self.clock.sleep.call_count, 60)


class MainTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "steamapps").mkdir()
        self.shutdown = mock.patch.object(ss, "shutdown").start()
        self.popen = mock.patch.object(ss.subprocess, "Popen").start()
        self.print = mock.patch("builtins.print").start()
        mock.patch.dict(ss.MANIFEST["AppState"]).start()
        self.addCleanup(mock.patch.stopall)

    def _main(self, root, sid, argv=()) -> None:
        with mock.patch.object(ss, "steam_root", return_value=root), \
                mock.patch.object(ss, "steamid64", return_value=sid), \
                mock.patch.object(sys, "argv", ["steam_setup.py", *argv]):
            ss.main()

    def _localconfig(self, steam: dict) -> Path:
        lc = self.root / "userdata" / "1" / "config" / "localconfig.vdf"
        lc.parent.mkdir(parents=True)
        lc.write_text(vdf.dumps({"UserLocalConfigStore": {"Software": {"Valve": {"Steam": steam}}}}))
        return lc

    def test_needs_root_and_login(self) -> None:
        for root, sid in ((None, SID), (self.root, None)):
            with self.assertRaises(SystemExit) as ex:
                self._main(root, sid)
            self.assertEqual(str(ex.exception), "Steam not set up / not logged in yet")
        self.shutdown.assert_not_called()

    def test_queues_download_and_sets_launch_options(self) -> None:
        lc = self._localconfig({"Apps": {"440": {"LaunchOptions": "-novid"}}})
        before = lc.read_text()
        self._main(self.root, SID, ["--launch-options", "+exec x"])
        self.shutdown.assert_called_once_with()
        man = vdf.loads((self.root / "steamapps" / "appmanifest_730.acf").read_text())
        self.assertEqual(man["AppState"]["appid"], "730")
        self.assertEqual(man["AppState"]["LastOwner"], SID)
        self.assertEqual(lc.with_suffix(".vdf.bak-cs2coach").read_text(), before)
        apps = vdf.loads(lc.read_text())["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]["Apps"]
        self.assertEqual(apps["730"]["LaunchOptions"], "+exec x")
        self.assertEqual(apps["440"]["LaunchOptions"], "-novid")
        self.assertEqual(self.popen.call_args.args[0], ["setsid", "steam", "-silent"])
        self.assertTrue(self.popen.call_args.kwargs["start_new_session"])

    def test_existing_manifest_and_lowercase_apps(self) -> None:
        man = self.root / "steamapps" / "appmanifest_730.acf"
        man.write_text("keep")
        lc = self._localconfig({"apps": {"730": {"cloud": "1"}}})
        self._main(self.root, SID)
        self.assertEqual(man.read_text(), "keep")
        self.assertNotIn("LastOwner", ss.MANIFEST["AppState"])
        self.print.assert_any_call("CS2 manifest already present, not touching it")
        steam = vdf.loads(lc.read_text())["UserLocalConfigStore"]["Software"]["Valve"]["Steam"]
        self.assertNotIn("Apps", steam)
        self.assertEqual(steam["apps"]["730"], {"cloud": "1", "LaunchOptions": "+exec autoexec"})

    def test_without_localconfig(self) -> None:
        self._main(self.root, SID)
        self.assertFalse((self.root / "userdata").exists())
        self.popen.assert_called_once()


if __name__ == "__main__":
    unittest.main()
