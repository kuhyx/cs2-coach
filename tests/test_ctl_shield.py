"""shield/cs2_shield.py: edge cases of the sysfs/proc readers, run() and the main loop."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shield"))
import cs2_shield as s


class Stop(Exception):
    """Breaks out of the endless poll loop."""


class ParseTest(unittest.TestCase):
    def test_empty_parts_skipped(self) -> None:
        self.assertEqual(s.parse_cpu_list("0-1,,4,\n"), [0, 1, 4])

    def test_size_without_unit(self) -> None:
        self.assertEqual(s._size_bytes("1024\n"), 1024)
        self.assertEqual(s._size_bytes(""), 0)


class SysfsTest(unittest.TestCase):
    def test_l3_groups_skips_unreadable_cpus(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for cpu in (0, 1):
                l3 = root / f"cpu{cpu}" / "cache" / "index3"
                l3.mkdir(parents=True)
                (l3 / "shared_cpu_list").write_text("0-1\n")
                (l3 / "size").write_text("32768K\n")
            (root / "cpu2").mkdir()  # offline: no cache dir
            bad = root / "cpu3" / "cache" / "index3"
            bad.mkdir(parents=True)
            (bad / "shared_cpu_list").write_text("3\n")
            (bad / "size").write_text("bad\n")
            self.assertEqual(s.l3_groups(root), [(32 << 20, [0, 1])])

    def test_game_pids_skips_dir_without_comm(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = Path(d)
            (proc / "10").mkdir()
            (proc / "20").mkdir()
            (proc / "20" / "comm").write_text("cs2\n")
            (proc / "20" / "cmdline").write_bytes(b"cs2\0")
            (proc / "self").mkdir()
            self.assertEqual(s.game_pids(proc), [20])

    def test_unidle_thread_gone(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = Path(d)
            for tid in ("5", "6"):
                (proc / "5" / "task" / tid).mkdir(parents=True)

            def get(tid: int) -> int:
                if tid == 5:
                    raise ProcessLookupError(tid)
                return s.os.SCHED_IDLE

            set_ = mock.Mock()
            self.assertEqual(s.unidle(5, proc, get=get, set_=set_), 1)
            self.assertEqual(set_.call_args.args[:2], (6, s.os.SCHED_OTHER))


class RunTest(unittest.TestCase):
    def test_success(self) -> None:
        res = mock.Mock(returncode=0)
        with mock.patch.object(s.subprocess, "run", return_value=res) as run:
            self.assertTrue(s.run(["true"]))
        run.assert_called_once_with(["true"], capture_output=True, text=True, check=False)

    def test_failure_logs_stdout_when_stderr_empty(self) -> None:
        res = mock.Mock(returncode=1, stderr="", stdout=" Access denied \n")
        with mock.patch.object(s.subprocess, "run", return_value=res), \
                self.assertLogs(s.log, "WARNING") as logs:
            self.assertFalse(s.run(["busctl", "call", "a", "b", "c"]))
        self.assertEqual(logs.records[0].getMessage(), "busctl call a b: Access denied")


class MainTest(unittest.TestCase):
    def _main(self, groups, game_pids, set_epp=None):
        """Run main() until Stop; returns (commands run, signal mock, log lines)."""
        cmds: list[list[str]] = []
        sig = mock.Mock(SIGTERM="TERM", SIGINT="INT")
        clock = mock.Mock()
        clock.sleep.side_effect = Stop
        patches = [
            mock.patch.object(s, "l3_groups", return_value=groups),
            mock.patch.object(s, "run", side_effect=lambda c: cmds.append(c) or True),
            mock.patch.object(s, "game_pids", **game_pids),
            mock.patch.object(s, "in_game_scope", return_value=False),
            mock.patch.object(s, "unidle", return_value=2),
            mock.patch.object(s, "set_epp", side_effect=set_epp or (lambda cpus, v: {})),
            mock.patch.object(s, "signal", sig),
            mock.patch.object(s, "time", clock),
            mock.patch.object(s.logging, "basicConfig"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        with self.assertLogs(s.log, "INFO") as logs, self.assertRaises(Stop):
            s.main()
        # game.slice's memory protection comes first, on any CPU
        self.assertEqual(cmds.pop(0)[3:], ["game.slice", "MemoryMin=6442450944", "MemoryLow=8589934592"])
        return cmds, sig, logs

    def test_split_loop_and_signal_handler(self) -> None:
        epp = mock.Mock(side_effect=lambda cpus, v: {0: "balance_performance"} if v == "performance" else {})
        cmds, sig, logs = self._main([(96 << 20, [0, 1]), (32 << 20, [2, 3])],
                                     {"return_value": [50]}, epp)
        self.assertEqual(logs.records[0].getMessage(), "game CPUs 0-1, others 2-3")
        self.assertEqual(cmds[0][-1], "AllowedCPUs=")
        self.assertEqual(cmds[1][:2], ["busctl", "call"])
        self.assertIn("cs2-game-50.scope", cmds[1])
        self.assertEqual(cmds[2][-1], "AllowedCPUs=2-3")
        msgs = [r.getMessage() for r in logs.records]
        self.assertIn("cs2 50: 2 thread(s) from SCHED_IDLE/BATCH to SCHED_OTHER", msgs)
        self.assertEqual([c.args[0] for c in sig.signal.call_args_list], ["TERM", "INT"])
        handler = sig.signal.call_args_list[0].args[1]
        with self.assertRaises(SystemExit) as ex:
            handler("TERM", None)
        self.assertEqual(ex.exception.code, 0)
        self.assertEqual(cmds[3][-1], "AllowedCPUs=")
        epp.assert_called_with([0], {0: "balance_performance"})

    def test_single_group_nothing_to_restore(self) -> None:
        cmds: list[list[str]] = []
        sig = mock.Mock(SIGTERM="TERM", SIGINT="INT")
        with mock.patch.object(s, "l3_groups", return_value=[(32 << 20, [0, 1])]), \
                mock.patch.object(s, "run", side_effect=lambda c: cmds.append(c) or True), \
                mock.patch.object(s, "game_pids", side_effect=Stop), \
                mock.patch.object(s, "signal", sig), \
                mock.patch.object(s.logging, "basicConfig"):
            with self.assertLogs(s.log, "INFO") as logs, self.assertRaises(Stop):
                s.main()
            self.assertEqual(logs.records[0].getMessage(), "game CPUs all, others unlimited")
            self.assertEqual([c[3] for c in cmds], ["game.slice", "user.slice"])  # memory protection, startup release
            handler = sig.signal.call_args_list[1].args[1]
            with self.assertRaises(SystemExit):
                handler("INT", None)
            self.assertEqual(len(cmds), 2)  # nothing limited, no EPP saved


if __name__ == "__main__":
    unittest.main()
