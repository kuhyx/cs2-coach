"""shield/cs2_shield.py: CPU split from the L3 layout, scope command, the poll loop."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shield"))
import cs2_shield as s  # noqa: E402


def fake_sysfs(root: Path, groups: dict[str, str]) -> Path:
    """groups: shared_cpu_list -> L3 size, e.g. {'0-5,12-17': '98304K'}."""
    for shared, size in groups.items():
        for cpu in s.parse_cpu_list(shared):
            l3 = root / f"cpu{cpu}" / "cache" / "index3"
            l3.mkdir(parents=True)
            (l3 / "shared_cpu_list").write_text(shared + "\n")
            (l3 / "size").write_text(size + "\n")
    (root / "cpufreq").mkdir()  # not a cpuN dir: ignored
    return root


class CpuListTest(unittest.TestCase):
    def test_round_trip(self) -> None:
        cpus = s.parse_cpu_list("0-5,12-17\n")
        self.assertEqual(cpus, [0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17])
        self.assertEqual(s.format_cpu_list(cpus), "0-5,12-17")
        self.assertEqual(s.format_cpu_list([3, 1, 2, 7]), "1-3,7")
        self.assertEqual(s.format_cpu_list([]), "")

    def test_mask_bytes(self) -> None:
        # 0-5 -> 0x3f; 12-15 -> 0xf0; 16-17 -> 0x03
        self.assertEqual(s.cpu_mask_bytes(s.parse_cpu_list("0-5,12-17")), [0x3F, 0xF0, 0x03])
        self.assertEqual(s.cpu_mask_bytes([]), [])


class SplitTest(unittest.TestCase):
    def test_x3d_game_gets_the_vcache_ccd(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = fake_sysfs(Path(d), {"0-5,12-17": "98304K", "6-11,18-23": "32768K"})
            game, others = s.split_cpus(s.l3_groups(root))
        self.assertEqual(s.format_cpu_list(game), "0-5,12-17")
        self.assertEqual(s.format_cpu_list(others), "6-11,18-23")

    def test_vcache_on_the_second_ccd(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = fake_sysfs(Path(d), {"0-7": "32M", "8-15": "96M"})
            game, others = s.split_cpus(s.l3_groups(root))
        self.assertEqual((game, others), (list(range(8, 16)), list(range(8))))

    def test_equal_ccds_game_takes_the_first(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = fake_sysfs(Path(d), {"0-7": "32768K", "8-15": "32768K"})
            game, _ = s.split_cpus(s.l3_groups(root))
        self.assertEqual(game, list(range(8)))

    def test_single_l3_splits_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = fake_sysfs(Path(d), {"0-15": "32768K"})
            self.assertEqual(s.split_cpus(s.l3_groups(root)), ([], []))


class ProcTest(unittest.TestCase):
    def test_finds_exact_comm_only(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = Path(d)
            for pid, comm, cg, cmd in ((10, "cs2", "0::/user.slice/x.scope", b"cs2\0+exec\0autoexec\0"),
                                       (11, "cs2-coach", "0::/", b""),
                                       (12, "cs2", "0::/game.slice/cs2-game-12.scope", b"cs2\0"),
                                       (13, "cs2", "0::/user.slice/y.scope", b"cs2\0+exec\0cs2coachclip\0")):
                (proc / str(pid)).mkdir()
                (proc / str(pid) / "comm").write_text(comm + "\n")
                (proc / str(pid) / "cgroup").write_text(cg + "\n")
                (proc / str(pid) / "cmdline").write_bytes(cmd)
            (proc / "self").mkdir()
            self.assertEqual(s.game_pids(proc), [10, 12])
            self.assertFalse(s.in_game_scope(10, proc))
            self.assertTrue(s.in_game_scope(12, proc))
            self.assertFalse(s.in_game_scope(99, proc))


class EppTest(unittest.TestCase):
    def test_set_and_restore(self) -> None:
        root = Path(tempfile.mkdtemp())
        for cpu, v in ((0, "balance_performance"), (1, "performance")):
            (root / f"cpu{cpu}" / "cpufreq").mkdir(parents=True)
            (root / f"cpu{cpu}" / s.EPP_FILE).write_text(v + "\n")
        old = s.set_epp([0, 1, 2], "performance", root)  # cpu2 has no EPP: skipped
        self.assertEqual(old, {0: "balance_performance"})
        self.assertEqual((root / "cpu0" / s.EPP_FILE).read_text(), "performance")
        s.set_epp([0], old, root)
        self.assertEqual((root / "cpu0" / s.EPP_FILE).read_text(), "balance_performance")


class UnidleTest(unittest.TestCase):
    def test_only_low_policies_move(self) -> None:
        root = Path(tempfile.mkdtemp())
        for tid in (7, 8, 9):
            (root / "7" / "task" / str(tid)).mkdir(parents=True)
        pol = {7: s.os.SCHED_IDLE, 8: s.os.SCHED_OTHER, 9: s.os.SCHED_BATCH}
        moved: list[tuple[int, int]] = []
        n = s.unidle(7, root, get=pol.__getitem__, set_=lambda t, p, _: moved.append((t, p)))
        self.assertEqual(n, 2)
        self.assertEqual(sorted(moved), [(7, s.os.SCHED_OTHER), (9, s.os.SCHED_OTHER)])

    def test_gone_process(self) -> None:
        self.assertEqual(s.unidle(123, Path(tempfile.mkdtemp())), 0)


class ScopeCommandTest(unittest.TestCase):
    def test_adopts_pid_with_cpus(self) -> None:
        cmd = s.scope_command(4242, [0, 1, 2, 3, 4, 5, 12, 13, 14, 15, 16, 17])
        i = cmd.index("ssa(sv)a(sa(sv))")
        self.assertEqual(cmd[i + 1:i + 4], ["cs2-game-4242.scope", "fail", "6"])
        self.assertEqual(cmd[i + 4:i + 8], ["PIDs", "au", "1", "4242"])
        j = cmd.index("AllowedCPUs")
        self.assertEqual(cmd[j:j + 6], ["AllowedCPUs", "ay", "3", "63", "240", "3"])
        self.assertEqual(cmd[-1], "0")  # no auxiliary units

    def test_no_split_no_cpus_property(self) -> None:
        cmd = s.scope_command(7, [])
        self.assertNotIn("AllowedCPUs", cmd)
        self.assertEqual(cmd[cmd.index("ssa(sv)a(sa(sv))") + 3], "5")


class MemoryTest(unittest.TestCase):
    def test_the_slice_is_protected_too(self) -> None:
        with mock.patch.object(s, "run", return_value=True) as run:
            self.assertTrue(s.protect_memory())
        run.assert_called_once_with(["systemctl", "set-property", "--runtime", "game.slice",
                                     "MemoryMin=6442450944", "MemoryLow=8589934592"])


class ShieldTest(unittest.TestCase):
    def setUp(self) -> None:
        self.calls: list[list[str]] = []
        patcher = mock.patch.object(s, "run", side_effect=lambda c: self.calls.append(c) or True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.unidled: list[int] = []
        p2 = mock.patch.object(s, "unidle", side_effect=lambda pid: self.unidled.append(pid) or 0)
        p2.start()
        self.addCleanup(p2.stop)
        self.epp: list = []
        p3 = mock.patch.object(s, "set_epp", side_effect=lambda cpus, v: self.epp.append((cpus, v))
                               or ({c: "balance_performance" for c in cpus} if v == "performance" else {}))
        p3.start()
        self.addCleanup(p3.stop)
        self.shield = s.Shield([0, 1], [2, 3])

    def kinds(self) -> list[str]:
        return [c[0] + (":" + c[-1] if c[0] == "systemctl" else "") for c in self.calls]

    def test_lifecycle(self) -> None:
        self.shield.tick([], set())
        self.assertEqual(self.calls, [])
        self.shield.tick([50], set())
        self.assertEqual(self.kinds(), ["busctl", "systemctl:AllowedCPUs=2-3"])
        self.calls.clear()
        self.shield.tick([50], {50})  # already moved, others already limited
        self.assertEqual(self.calls, [])
        self.shield.tick([50, 51], {50})  # a restart races the old process
        self.assertEqual(self.kinds(), ["busctl"])
        self.calls.clear()
        self.shield.tick([], set())
        self.assertEqual(self.kinds(), ["systemctl:AllowedCPUs="])
        self.assertFalse(self.shield.limited)

    def test_epp_performance_while_running(self) -> None:
        self.shield.tick([50], set())
        self.shield.tick([50], {50})
        self.assertEqual(self.epp, [([0, 1], "performance")])
        self.shield.tick([], set())
        self.assertEqual(self.epp[1], ([0, 1], {0: "balance_performance", 1: "balance_performance"}))
        self.assertEqual(self.shield.epp_saved, {})

    def test_unidles_every_poll(self) -> None:
        self.shield.tick([50], set())
        self.shield.tick([50], {50})
        self.assertEqual(self.unidled, [50, 50])

    def test_single_ccd_never_limits_others(self) -> None:
        shield = s.Shield([], [])
        shield.tick([50], set())
        self.assertEqual(self.kinds(), ["busctl"])
        shield.tick([], set())
        self.assertEqual(self.kinds(), ["busctl"])


if __name__ == "__main__":
    unittest.main()
