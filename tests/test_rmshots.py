"""coach.rmshots: Recoil Master's shots are his rifle sprays of 1 s or more, not his presses
(idea 1797797687-2)."""
from __future__ import annotations

from pathlib import Path

import pytest

from coach import history, rmactive, rmshots, sprayholds
from coach import rmladder as R
from coach import session_math as SM
from tests.test_rmladder import SPRAY, T0, inputs, result

GUNS = [[T0, "weapon_ak47"], [T0 + 20, "weapon_knife_t"], [T0 + 30, "weapon_m4a1"]]


def hold(a: float, b: float) -> list[tuple[float, str, str]]:
    return [(T0 + a, "b+", "1"), (T0 + a + 0.001, "b+", "2"), (T0 + b, "b-", "1")]


def test_the_shots_are_his_rifle_sprays() -> None:
    evs = hold(1, 3) + hold(5, 5.5) + hold(8, 8.1) + hold(21, 23) + hold(31, 32) + hold(200, 203)
    ev = {"shots": 6, "need_shots": 2, "seen_map": True, "ok_time": True, "guns_t": GUNS}
    assert rmshots.apply(ev, evs, [(T0, T0 + 100)]) == 2  # AK and M4A4; the burst, tap, knife and late one: no
    assert (ev["clicks"], ev["shots"], ev["shots_of"]) == (6, 2, "sprays")
    assert (ev["ok_shots"], ev["countable"], ev["verified"]) == (True, True, True)
    assert rmshots.apply(ev, evs, [(T0, T0 + 10)]) == 1 and ev["clicks"] == 6  # again: the presses stay
    assert (ev["ok_shots"], ev["countable"], ev["verified"]) == (False, False, False)
    ev = {"need_shots": 0}
    assert rmshots.apply(ev, [], [(T0, T0 + 10)]) == 0 and ev["clicks"] == 0 and ev["ok_shots"]
    assert (ev["countable"], ev["verified"]) == (False, False)  # never on the map
    assert rmactive.HOLD_S == sprayholds.MIN_S == 1.0


def test_twenty_presses_are_no_twenty_sprays(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 30, 30, 30) + result(70, 30, 30, 28)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    taps = [(40 + i, 40.1 + i) for i in range(20)]  # the board's buttons
    ins = [inputs(tmp_path / "i.csv.gz", [(3.6, 29.8), *taps, (73.0, 99.7)])]
    ev = {"guns_t": GUNS[:1], "kills": 0, "need_min": 2, "seen_map": True, "shots": 22, "need_shots": 20,
          "ok_shots": True, "verified": True, "countable": True, "active_min": 9}
    assert SM.score(SPRAY, ins, [(T0, T0 + 120)], 120, ev) is not None
    assert (ev["shots"], ev["clicks"], ev["active_min"]) == (2, 22, 2)
    assert (ev["ok_shots"], ev["countable"], ev["verified"]) == (False, False, False)
    assert {"shots_of", "clicks"} <= set(history.KEEP)
