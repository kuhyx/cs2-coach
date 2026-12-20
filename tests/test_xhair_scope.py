"""An AWP or Scout rep starts scoped (idea 1797606364-1): coach.xhairscope and its plugin source."""
from __future__ import annotations

import unittest

from coach import review
from coach import xhairreplay as xr
from coach import xhairscope as xsc
from coach import xhairscore as xs

CHECK = "an AWP or Scout rep starts scoped; an unscoped shot is a lost 'noscope' (null on other guns)"
SRC = xr.ROOT / "plugins" / "XhairReplay"


def rep(weapon: str = "weapon_awp", result: str = "won", scoped: bool | None = True, forced: bool = True, **kw) -> dict:
    r = {"result": result, "won": result == "won", "weapon": weapon, "scoped": scoped, "scope_forced": forced}
    if scoped is None:
        del r["scope_forced"]
        r["scoped"] = None
    return r | kw


class ScopeTest(unittest.TestCase):
    def test_classes(self) -> None:
        self.assertTrue(xsc.sniper(rep()))
        self.assertTrue(xsc.sniper(rep("weapon_ssg08")))
        self.assertFalse(xsc.sniper(rep("weapon_ak47", scoped=None)))
        self.assertTrue(xsc.noscope(rep(result="noscope")))
        self.assertFalse(xsc.noscope(rep()))

    def test_rows(self) -> None:
        noscope = rep(result="noscope", scoped=False, height_off=None)
        ok = [rep(), rep("weapon_ssg08", "lost"), rep("weapon_ak47", scoped=None), noscope, {"event": "complete"}]
        self.assertTrue(xsc.scope_ok(ok))
        self.assertFalse(xsc.scope_ok([]))  # no row says "scoped"
        self.assertFalse(xsc.scope_ok([{"result": "timeout"}]))
        self.assertTrue(xsc.scope_ok([rep("weapon_ak47", scoped=None) | {"scoped": None}]))  # no sniper rep: fine
        self.assertTrue(dict(xr.test_checks(ok))[CHECK])
        for bad in ([rep("weapon_ak47", scoped=True)],  # a gun with no scope says nothing
                    [rep(scoped=None)],  # a sniper rep says scoped
                    [rep(forced=None)],  # ... and whether it was forced
                    [rep(result="noscope", scoped=True)],  # noscope is unscoped
                    [rep(result="noscope", scoped=False, won=True)], [rep(result="noscope", scoped=False, height_off=3.0)],
                    [rep(result="height", scoped=False)]):  # unscoped, but not told noscope
            self.assertFalse(xsc.scope_ok(bad), bad)
            self.assertFalse(dict(xr.test_checks(bad))[CHECK], bad)

    def test_noscope_is_a_loss(self) -> None:
        r = rep(result="noscope", scoped=False, shots=1, hits=1, head_hits=1, first_head=True, height_off=None)
        self.assertFalse(xs.won(r))
        self.assertIn("noscope", review.FAIL)

    def test_plugin_matches(self) -> None:
        src = (SRC / "XhairReplay.Scope.cs").read_text()
        for gun in xsc.SNIPERS:
            self.assertIn(f'"{gun}"', src)
        self.assertIn(f'NoScopeNote = "{xsc.NOTE}"', src)
        self.assertIn("ScopeGapS = 0.1f", src)
        self.assertIn('EndRep("noscope")', (SRC / "XhairReplay.cs").read_text())
        self.assertIn("ScopeIn(me, s);", (SRC / "XhairReplay.Draw.cs").read_text())
        self.assertIn("Scoped() && Judge(", (SRC / "XhairReplay.Judge.cs").read_text())


if __name__ == "__main__":
    unittest.main()
