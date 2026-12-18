"""A dead rep ends early (idea 1797519772-6): the self-test's check on the logged dead clock."""
from __future__ import annotations

import unittest

from coach import xhairreplay as xr
from coach import xhairscore as xs

CHECK = "his head out of sight 1 s after a shot (2 s with none) ends the rep"


def rep(result: str = "won", seen_t: float | None = 1.2, hidden_s: float | None = 0.0, shots: int = 1) -> dict:
    return {"result": result, "seen_t": seen_t, "hidden_s": hidden_s, "shots": shots}


class DeadTest(unittest.TestCase):
    def test_the_check(self) -> None:
        ok = [rep(), rep("timeout_missed", hidden_s=1.02), rep("timeout_noshot", hidden_s=2.0, shots=0),
              rep("timeout_unseen", seen_t=None, hidden_s=None, shots=3), {"event": "complete"}]
        self.assertTrue(xs.dead_ok(ok))
        self.assertTrue(dict(xr.test_checks(ok))[CHECK])
        for bad in ([], [{"event": "complete"}], [rep(seen_t=None, hidden_s=None)],  # no seen rep
                    [rep("timeout_missed", hidden_s=1.5)],  # it went on past 1 s after his shot
                    [rep("timeout_noshot", hidden_s=2.5, shots=0)], [rep(hidden_s=-0.1)],
                    [rep(hidden_s=None)], [rep(), {"result": "lost", "seen_t": 0.5}],  # seen, no dead clock
                    [rep(), rep("timeout_unseen", seen_t=None, hidden_s=0.3)],
                    [rep(), {"result": "timeout_unseen", "seen_t": None}]):  # a row from before: no hidden_s
            self.assertFalse(xs.dead_ok(bad), bad)

    def test_limits_match_the_plugin(self) -> None:
        self.assertEqual((xs.HIDDEN_SHOT_S, xs.HIDDEN_NOSHOT_S), (1.0, 2.0))
        src = (xr.ROOT / "plugins" / "XhairReplay" / "Model.cs").read_text()
        self.assertIn("public const float HiddenShotS = 1f, HiddenNoShotS = 2f;", src)


if __name__ == "__main__":
    unittest.main()
