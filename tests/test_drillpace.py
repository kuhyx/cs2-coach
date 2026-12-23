"""plugins/DrillCore/Pace.cs: the self-test's game speed follows what the PC can run (2026-12-23: the peeks e2e of
unchanged code failed at load 45-55, 51 ticks a frame)."""
from __future__ import annotations

import re
import unittest
from collections.abc import Callable

from coach.paths import ROOT

CORE = ROOT / "plugins" / "DrillCore"
PACE = (CORE / "Pace.cs").read_text()
K = {k: float(v) for k, v in re.findall(r"(\w+) = ([\d.]+)f?[,;]", PACE)}


def run(top: float, runs: Callable[[int], float], windows: int = 120) -> list[float]:
    """Pace.Next with its own numbers: the speeds. `runs`: the share of the asked ticks the server gets to in a window."""
    speed, bad, good, out = top, 0, 0, []
    for i in range(windows):
        if runs(i) < K["Behind"]:
            good, bad = 0, bad + 1
            if bad >= K["BadWindows"]:
                speed = min(K["Low"], top)
        else:
            bad, good = 0, good + 1
            if good >= K["GoodWindows"]:
                good, speed = 0, min(top, speed * K["Up"])
        out.append(speed)
    return out


class PaceTest(unittest.TestCase):
    def test_an_idle_pc_and_one_hitch_keep_the_top_speed(self) -> None:
        self.assertEqual(set(run(8, lambda _: 1)), {8})
        self.assertEqual(set(run(8, lambda i: 0.1 if i == 20 else 1)), {8})

    def test_a_loaded_pc_plays_at_4_and_no_slower(self) -> None:
        # a frame over 0.1 s: behind by the same share at any speed; it once went down to 1 and had no time left
        self.assertEqual(set(run(8, lambda _: 0.3)[1:]), {4})
        self.assertEqual(set(run(4, lambda _: 0.3)), {4})
        self.assertEqual(set(run(2, lambda _: 0.3)), {2})

    def test_back_to_the_top_speed_once_the_load_is_gone(self) -> None:
        speeds = run(8, lambda i: 0.3 if 20 < i < 60 else 1)
        self.assertEqual((speeds[59], speeds[-1]), (4, 8))

    def test_only_a_self_test_gets_it(self) -> None:
        self.assertIn("if (Test && s.Timescale > 1) StartPace(s.Timescale);", (CORE / "Drill.cs").read_text())
        self.assertEqual([p.name for p in sorted(CORE.glob("*.cs")) if '"host_timescale' in p.read_text()], ["Pace.cs"])
