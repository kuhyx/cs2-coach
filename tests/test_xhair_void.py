"""A rep he starts in view of: the bot holds fire until the grace runs out, a death before it is "void"
(coach.xhairvoid, plugins/XhairReplay/XhairReplay.Void.cs, idea 1797771641-2)."""
from __future__ import annotations

import unittest
from unittest import mock

from coach import history, xhairchecks, xhairhint, xhairplace, xhairreplay as xr, xhairscore as xs, xhairvoid as V


def rep(result: str = "won", **kw: object) -> dict:
    return {"t": 1.0, "spot": 1, "label": "s1", "result": result, "won": result == "won", "hits": 1, "head_hits": 1,
            "off_deg": 2.0, "height_off": -1.0, "side_off": 1.0, "run_len": 5, "grace": 0.5, "secs": 1.5,
            "start_visible": False, "fire_from": None, "engaged_s": None, "engaged_by": None} | kw


def flick(result: str = "lost", grace: float = 0.61, **kw: object) -> dict:
    return rep(result, **({"kind": "flick", "start_visible": True, "grace": grace, "fire_from": round(grace + 0.2, 2)} | kw))


class VoidTest(unittest.TestCase):
    def test_plugin_matches(self) -> None:
        src = (xr.ROOT / "plugins" / "XhairReplay" / "XhairReplay.Void.cs").read_text()
        self.assertIn("const float FlickHoldS = 0.2f;", src)
        self.assertEqual(V.HOLD_S, 0.2)
        self.assertIn('EndRep(VoidRep() ? "void" : "lost")', (xr.ROOT / "plugins" / "XhairReplay" / "XhairReplay.cs").read_text())
        self.assertIn(f"const float TestDieS = {V.TEST_DIE_S}f;", src)
        self.assertIn(f"const int TestVoidAfter = {V.TEST_VOID_AFTER};", src)
        self.assertIn("if (TestDie(me, t)) return;", (xr.ROOT / "plugins" / "XhairReplay" / "XhairReplay.Judge.cs").read_text())

    def test_counted(self) -> None:
        self.assertTrue(V.counted(rep()))
        self.assertFalse(V.counted(rep("void")))
        self.assertFalse(V.counted({"event": "away"}))

    def test_past_leaves_void_out(self) -> None:
        rows = [rep(map="de_dust2"), rep("void", map="de_dust2"), rep(map="de_mirage"), {"event": "timeup", "map": "de_dust2"}]
        h = [{"drill": "xhair", "date": "2026-12-22", "rows": rows}, {"drill": "spray", "rows": rows}, {"drill": "xhair"}]
        with mock.patch.object(history, "load", return_value=h):
            got = V.past("de_dust2")
        self.assertEqual([(r["result"], r["_date"]) for r in got], [("won", "2026-12-22")])
        self.assertIs(xr.past, V.past)

    def test_score_leaves_void_out(self) -> None:
        reps = [rep()] * 5 + [flick("void", secs=0.2)] * 2
        g = xs.score(reps)
        self.assertEqual((g["reps"], g["won"], g["runs"], g["void"], g["fails"]), (5, 5, 1, 2, {}))
        self.assertEqual(g["spots"]["1"]["reps"], 5)
        self.assertEqual(xs.score(reps, wins=[(100.0, 200.0)])["void"], 0)  # outside the session's windows
        lap = [rep(test=1, test_rep=i, test_len=2, spot=i) for i in (1, 2)]
        g = xs.score([lap[0], flick("void", secs=0.2, test=1, test_rep=2, test_len=2, spot=2), lap[1]])
        self.assertEqual((g["test_laps"], g["clean_laps"]), (1, 1))  # the void rep is no step of the lap

    def test_hold(self) -> None:
        self.assertTrue(V.hold_ok([rep(), flick(engaged_s=0.81, engaged_by="saw you"), flick(), {"event": "away"}]))
        self.assertTrue(V.hold_ok([flick(engaged_s=0.3, engaged_by="got hit")]))  # his hit releases it at once
        self.assertFalse(V.hold_ok([rep()]))  # no rep in view from its start
        self.assertFalse(V.hold_ok([flick(engaged_s=0.4, engaged_by="saw you")]))  # fired before the grace + 0.2 s
        self.assertFalse(V.hold_ok([flick(), rep(fire_from=0.7)]))  # a hold on a rep not in view from its start
        self.assertFalse(V.hold_ok([flick(fire_from=0.61)]))  # the hold not past the grace
        self.assertFalse(V.hold_ok([flick(fire_from=None)]))

    def test_void(self) -> None:
        self.assertTrue(V.void_ok([flick("void", secs=0.2), flick("lost", secs=1.02, grace=0.61), rep("lost", secs=0.2)]))
        self.assertFalse(V.void_ok([rep("void", secs=0.2)]))  # not in view from its start
        self.assertFalse(V.void_ok([flick("void", secs=0.9)]))  # past the grace: a loss
        self.assertFalse(V.void_ok([flick("lost", secs=0.2)]))  # before the grace: should be void
        self.assertTrue(V.void_ok([flick("lost", secs=None)]))
        self.assertFalse(V.void_ok([rep("lost", secs=0.2), {"event": "away", "start_visible": True}]))  # none in view

    def test_staged(self) -> None:
        def session(*reps: dict, ended: int | None = None) -> list[dict]:
            n = sum(map(V.counted, reps))
            return [*reps, {"event": "complete", "reps": n if ended is None else ended, "spots": 2}]
        died = flick("void", secs=0.3, spot=2, label="s2", test=1, test_rep=2)
        again = flick("lost", secs=1.2, spot=2, label="s2", test=1, test_rep=2)
        ok = [rep(), {"event": "away"}, rep(spot=2, label="s2"), died, again, rep()]
        self.assertTrue(V.staged_ok(session(*ok)))
        self.assertTrue(V.staged_ok([rep(), died, again, {"event": "timeup", "reps": 2}]))
        self.assertFalse(V.staged_ok(session(*ok, ended=5)))  # the plugin counted the void rep
        self.assertFalse(V.staged_ok(session(rep(), again)))  # none staged
        self.assertFalse(V.staged_ok(session(rep(), died, again, died, again)))  # staged twice
        self.assertFalse(V.staged_ok(session(rep(), died)))  # no rep after it
        self.assertFalse(V.staged_ok([rep(), died, again]))  # no end row
        self.assertFalse(V.staged_ok(session(rep(), died, rep())))  # another spot next
        self.assertFalse(V.staged_ok(session(rep(), died, again | {"test_rep": 3})))  # the test lap stepped
        self.assertFalse(V.staged_ok(session(rep(), died | {"start_visible": False}, again)))
        self.assertFalse(V.staged_ok(session(rep(), died | {"engaged_s": 0.25}, again)))  # the bot was released
        self.assertFalse(V.staged_ok(session(rep(), died | {"secs": 0.1}, again)))  # not the staged death
        self.assertFalse(V.staged_ok(session(rep(), died | {"secs": 0.7}, again)))  # past the grace
        self.assertFalse(V.staged_ok(session(rep(), died | {"secs": None}, again)))

    def test_hint_and_place_skip_void(self) -> None:
        rows = [{**r, "hint": False, "place": False, "place_s": None} for r in (rep(), rep("lost"))]
        void = {**flick("void", secs=0.3), "hint": True, "place": True, "place_s": 0.1}
        self.assertEqual(xhairhint.hint_ok([rows[0], void, rows[1]]), xhairhint.hint_ok(rows))
        self.assertEqual(xhairplace.place_ok([rows[0], void, rows[1]], {}), xhairplace.place_ok(rows, {}))

    def test_e2e_checks(self) -> None:
        reps = [flick(engaged_s=0.81, engaged_by="saw you", secs=1.0), flick("void", secs=0.3), flick(secs=1.0),
                {"event": "complete", "reps": 2}]
        self.assertEqual(V.checks(reps), [(V.CHECK_HOLD, True), (V.CHECK_VOID, True), (V.CHECK_STAGED, True)])
        names = [n for n, _ in xhairchecks.test_checks(reps)]
        self.assertIn(V.CHECK_HOLD, names)
        self.assertIn(V.CHECK_VOID, names)
        self.assertIn(V.CHECK_STAGED, names)


if __name__ == "__main__":
    unittest.main()
