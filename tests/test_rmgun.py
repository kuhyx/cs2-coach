"""coach.rmgun: the spray ladder per gun, its rung as the app's sentence, the minutes off it."""
from __future__ import annotations

import json
import time
import unittest
from datetime import date
from unittest import mock

import test_practice  # its fixtures; a module import, so its tests are not collected twice here
from test_rmladder import SPRAY, T0, row

from coach import gui_data as G
from coach import practice as P
from coach import rmgun as RG


def spray(dt: float, gun: str | None, bt: int | None, ladder: bool, hold: float | None = 3.0, fired: int = 30) -> dict:
    return row(gun, bt, fired, fired) | {"t": T0 + dt, "hold_s": hold, "ladder": ladder}


def test_load_before_the_first_save_reads_the_old_pointer() -> None:
    assert RG.load(SPRAY) == {"ak47": 0, "m4a1": 0, "m4a1_silencer": 0}
    G.save_tracker({"sessions": [{"drill": "spray", "value": 75, "workshop": 3100869952}]})
    assert RG.load(SPRAY) == {"ak47": 60, "m4a1": 15, "m4a1_silencer": 0}
    RG.PTR.write_text(json.dumps({"weapon_ak47": {"cleared": 3}, "weapon_m4a1": None}))
    assert RG.load(SPRAY) == {"ak47": 3, "m4a1": 0, "m4a1_silencer": 0}


def test_known_once_saved_or_logged() -> None:
    assert not RG.known(SPRAY)
    G.save_tracker({"sessions": [{"drill": "spray", "value": 4, "workshop": 3100869952}]})
    assert RG.known(SPRAY)
    G.save_tracker({"sessions": []})
    RG.PTR.write_text("{}")
    assert RG.known(SPRAY)


def test_sentence_and_the_plan_the_app_gets() -> None:
    assert RG.sentence({}) == "AK 10%: mode 3, dot 3, impacts on."
    assert RG.sentence({"ak47": 60, "m4a1": 37, "m4a1_silencer": 37}) == "M4A4 25%: mode 3, dot 3, impacts off, no hints."
    assert RG.sentence({"ak47": 18, "m4a1": 12, "m4a1_silencer": 12}) == "M4A4 50%: mode 3, dot 3, impacts on."
    assert RG.sentence({"ak47": 18, "m4a1": 18, "m4a1_silencer": 18}) == "AK 75%: mode 3, dot 3, impacts on."
    assert RG.sentence(dict.fromkeys(("ak47", "m4a1", "m4a1_silencer"), 60)) is None
    p = {"drills": [SPRAY | {}, {"id": "xhair", "how": "Hold it."}]}
    assert [d["how"] for d in RG.how(p)["drills"]] == ["AK 10%: mode 3, dot 3, impacts on.", "Hold it."]
    RG.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": 60} for g in ("ak47", "m4a1", "m4a1_silencer")}))
    assert RG.how({"drills": [SPRAY | {}]})["drills"][0]["how"] == SPRAY["how"]  # all cleared: the drill's own
    assert RG.how({}) == {}
    RG.PTR.unlink()
    sp = next(d for d in G.state()["plan"]["drills"] if d["id"] == "spray")
    assert sp["how"] == "AK 10%: mode 3, dot 3, impacts on."


def test_save_keeps_each_gun_as_measured() -> None:
    ev = {"log": {"ladder": {"ak47": 2, "m4a1": 1, "m4a1_silencer": 0}, "rung": 3}}
    RG.save({"id": "xhair"}, ev)
    assert not RG.PTR.exists()  # not the ladder drill
    RG.save(SPRAY, {})
    assert not RG.PTR.exists()  # nothing measured: unchanged
    RG.save(SPRAY, ev)
    saved = json.loads(RG.PTR.read_text())
    assert saved["weapon_ak47"] == {"cleared": 2, "next": "AK-47 10% mode 3, dot 2"}
    assert RG.load(SPRAY) == {"ak47": 2, "m4a1": 1, "m4a1_silencer": 0}
    RG.save(SPRAY, {"log": {"ladder": {"ak47": 60, "m4a1": 60, "m4a1_silencer": 60}, "rung": 180}})
    assert json.loads(RG.PTR.read_text())["weapon_m4a1_silencer"] == {"cleared": 60, "next": None}  # all done


def test_minutes_off_the_ladder_are_named_and_still_count() -> None:
    rs = [spray(10, "ak47", 10, True, 26.0), spray(70, "m4a1", 25, False), spray(75, "ak47", 10, True),
          spray(130, "m4a1", 25, False, None), spray(131, "m4a1", 25, False, 1.0, fired=2),  # a tap: no spray
          spray(250, "m4a1_silencer", 10, False)]
    ts = [T0 + x for x in (5, 65, 125, 185, 245, 305)]  # minute 3 has no spray: the nearest (t 250, minute 4)
    ev = {"active_min": 6, "ok_time": True, "verified": True}
    RG.off_ladder(ev, ts, rs)
    assert (ev["active_min"], ev["ok_time"], ev["verified"]) == (6, True, True)
    assert ev["off_ladder_min"] == {"m4a1 25%": 1, "m4a1_silencer 10%": 3}  # minutes 2; 3, 4, 5 (nearest)


class FinishTest(unittest.TestCase):
    """finish() keeps the pointers: the measured clears, short or logged; none is asked for."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def active(self, **extra: object) -> None:
        P._save_active({"drill": "spray", "started": time.time() - 600, "date": date.today().isoformat(),
                        "how": "netcon", "map": "recoil_master", "id": 3100869952, "mode": None, "server": None,
                        "minutes": 30, "stage": "run"} | extra)

    def test_partial_and_logged_save_the_ladder(self) -> None:
        log = {"ladder": {"ak47": 2, "m4a1": 0, "m4a1_silencer": 0}, "rung": 2}
        ev = {"verified": False, "countable": True, "active_min": 4, "shots": 40, "score": 2, "log": log}
        self.active()
        with mock.patch.object(P, "evidence", return_value=ev):
            out = P.finish()
        self.assertEqual((out["logged"], RG.load(SPRAY)["ak47"]), (None, 2))
        self.active()
        done = {"ladder": {"ak47": 3, "m4a1": 0, "m4a1_silencer": 0}, "rung": 3}
        ev |= {"verified": True, "ask_score": False, "active_min": 30, "score": 3, "log": done}
        with mock.patch.object(P, "evidence", return_value=ev):
            self.assertEqual(P.finish()["logged"], 3)  # no number typed
        self.assertEqual(RG.load(SPRAY)["ak47"], 3)
        self.assertEqual(G.load_tracker()["sessions"][-1]["value"], 3)

    def test_a_dropped_one_keeps_its_measured_rungs(self) -> None:
        """Review 1797797687: verified, but dropped, so its clears were lost; then the app asked for them."""
        a = {"drill": "spray"}
        ev = {"verified": True, "log": {"ladder": {"ak47": 7, "m4a1": 0, "m4a1_silencer": 0}}}
        RG.keep(a, None)
        RG.keep(a, ev | {"log": None})
        self.assertFalse(RG.PTR.exists())  # no spray printed: nothing measured
        RG.keep(a, ev)
        self.assertEqual(RG.load(SPRAY)["ak47"], 7)
        ev["log"]["ladder"]["ak47"] = 9  # 40 of its 76 minutes, then CS2 crashed
        RG.keep(a, ev | {"verified": False, "countable": True})
        self.assertEqual(RG.load(SPRAY)["ak47"], 9)

    def test_a_rung_that_cannot_be_saved_never_stops_the_session_end(self) -> None:
        ev = {"verified": True, "log": {"ladder": {"ak47": 7, "m4a1": 0, "m4a1_silencer": 0}}}
        with mock.patch.object(RG, "save", side_effect=OSError("disk full")), self.assertLogs(RG.log, "ERROR") as said:
            RG.keep({"drill": "spray"}, ev)
        self.assertIn("the rung of spray not kept", said.output[0])
        self.assertFalse(RG.PTR.exists())
