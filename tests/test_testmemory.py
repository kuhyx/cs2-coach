"""coach.testmemory: the test servers' MemoryHigh, the swap it needs, and what each really took."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import peekserver, testmemory as M, testserver as T


class MemoryTest(unittest.TestCase):
    """The test units' MemoryHigh and their honest footprint (kuhy, 2026-12-18: "make the peaks 10x smaller")."""

    def test_memhigh_default_override_and_off(self) -> None:
        with mock.patch.dict(os.environ):
            os.environ.pop("CS2COACH_TEST_MEMHIGH", None)
            self.assertEqual(M.memhigh(), M.MEMHIGH)
            for v, want in (("300M", "300M"), ("0", ""), ("", "")):
                os.environ["CS2COACH_TEST_MEMHIGH"] = v
                self.assertEqual(M.memhigh(), want)
            cmd = M.unit_command("de_dust2")  # off: the live line as it is
        self.assertEqual(cmd, peekserver.unit_command("de_dust2"))

    def test_a_server_is_capped_only_where_its_swap_fits(self) -> None:
        gb = 1 << 30
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(M.subprocess, "run", return_value=mock.Mock(stdout="/board.slice/side.slice/x.service\n")):
            root = Path(tmp)
            side = root / "board.slice" / "side.slice"
            (side / "x.service").mkdir(parents=True)

            def fits(n: int, limit: object, used: int) -> bool:
                for d, m, u in ((side.parent, "max", 0), (side, limit, used)):
                    (d / "memory.swap.max").write_text(f"{m}\n")
                    (d / "memory.swap.current").write_text(f"{u}\n")
                return M.swap_fits(T.Slot(n), root)

            self.assertTrue(fits(8, "max", 50 * gb))  # no limit (a session outside the board)
            # the board's 2 GB: two servers, also when all look before the first one swapped
            self.assertEqual([fits(n, 2 * gb, 0) for n in range(4)], [True, True, False, False])
            self.assertTrue(fits(1, 2 * gb, M.SWAP_NEED))
            self.assertFalse(fits(0, 2 * gb, 2 * gb))  # full of something else

    def test_footprint_is_ram_plus_swap(self) -> None:
        out = "MemoryCurrent=146800640\nMemoryPeak=152043520\nMemorySwapCurrent=891289600\nMemorySwapPeak=[not set]\n"
        with mock.patch.object(M.subprocess, "run", return_value=mock.Mock(stdout=out)) as run:
            line = M.footprint(T.Slot(2))
        self.assertIn("cs2-coach-peekserver-test2.service", run.call_args[0][0])
        self.assertEqual(line, "test server 2 memory: RAM 140 MB now, 145 MB peak; swap 850 MB now, 0 MB peak; "
                               "real footprint 990 MB")
        with mock.patch.object(M.subprocess, "run", return_value=mock.Mock(stdout="MemoryCurrent=[not set]\n")):
            self.assertEqual(M.footprint(T.FIRST), "")  # not running

    def test_stopper_says_the_footprint_then_stops(self) -> None:
        stop, said = mock.Mock(), []
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(peekserver, "MARK", Path(tmp) / "m.json"), \
                mock.patch.object(M, "footprint", return_value="test server 0 memory: ...") as fp:
            M.stopper(T.FIRST, stop, said.append)()  # not the coach's, not forced: nothing to say
            self.assertEqual((said, fp.call_count), ([], 0))
            M.stopper(T.FIRST, stop, said.append)(force=True)
            peekserver.MARK.write_text("{}")
            fp.return_value = ""  # gone already: nothing to say
            M.stopper(T.FIRST, stop, said.append)()
        self.assertEqual(said, ["test server 0 memory: ..."])
        self.assertEqual(stop.call_args_list, [mock.call(force=False), mock.call(force=True), mock.call(force=False)])
        with mock.patch.object(peekserver, "stop") as live, mock.patch.object(M, "footprint", return_value=""):
            M.stopper(T.FIRST)(force=True)  # by default: peekserver's stop
        live.assert_called_once_with(force=True)


if __name__ == "__main__":
    unittest.main()
