"""coach.rmnow: the spray rung to do now on the app's live session, and his answer to "which rung?"."""
from __future__ import annotations

import json
import time
import unittest
from datetime import date
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here
from test_rmladder import SPRAY

from coach import gui_data as G
from coach import practice as P
from coach import rmgun as RG
from coach import rmnow as N

PLAN = {"drills": [{"id": "xhair", "metric": "pct"}, SPRAY]}


def test_live_adds_the_rung_only_to_the_spray_ladder() -> None:
    assert N.live(None, PLAN) is None
    other = {"drill": "xhair", "evidence": {}}
    assert N.live(other, PLAN) is other
    a = N.live({"drill": "spray", "evidence": {}}, PLAN)
    assert a == {"drill": "spray", "evidence": {}, "rung": "AK 10%: mode 3, dot 3, impacts on.", "ask_rung": True}
    log = {"ladder": {"ak47": 14, "m4a1": 0, "m4a1_silencer": 0}}  # this session's clears win over the file
    RG.PTR.write_text(json.dumps({"weapon_ak47": {"cleared": 2}}))
    a = N.live({"drill": "spray", "evidence": {"log": log}}, PLAN)
    assert (a["rung"], a["ask_rung"]) == ("AK 50%: mode 3, dot 2.", False)
    RG.PTR.write_text(json.dumps({f"weapon_{g}": {"cleared": 60} for g in ("ak47", "m4a1", "m4a1_silencer")}))
    assert N.live({"drill": "spray"}, PLAN)["rung"] == "Every rung cleared."


def test_set_rung_fills_the_guns_in_order() -> None:
    N.set_rung(PLAN, 12)
    assert RG.load(SPRAY) == {"ak47": 12, "m4a1": 0, "m4a1_silencer": 0}
    assert json.loads(RG.PTR.read_text())["weapon_ak47"]["next"] == "AK-47 50% mode 3, dot 3, impacts on"
    N.set_rung(PLAN, 75)
    assert RG.load(SPRAY) == {"ak47": 60, "m4a1": 15, "m4a1_silencer": 0}
    assert RG.known(SPRAY)
    with pytest.raises(KeyError):
        N.set_rung({"drills": [{"id": "xhair"}]}, 3)


class StateTest(unittest.TestCase):
    """The app's state carries the running spray session's rung; the "rung" action sets it."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def test_state_and_apply(self) -> None:
        P._save_active({"drill": "spray", "started": time.time() - 600, "date": date.today().isoformat(),
                        "how": "netcon", "map": "recoil_master", "id": 3100869952, "mode": None, "server": None,
                        "minutes": 30, "stage": "run"})
        with mock.patch.object(P, "evidence", return_value={"verified": False}):
            a = G.state()["active"]
            self.assertEqual((a["rung"], a["ask_rung"]), ("AK 10%: mode 3, dot 3, impacts on.", True))
            G.apply("rung", {"value": "13"})
            a = G.state()["active"]
            self.assertEqual((a["rung"], a["ask_rung"]), ("AK 50%: mode 3, dot 3, impacts off.", False))
        for bad in ({"value": 181}, {"value": "x"}, {}):
            with self.assertRaises(G.BadRequest):
                G.apply("rung", bad)
