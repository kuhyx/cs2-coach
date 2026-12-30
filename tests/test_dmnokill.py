"""coach.dmnokill (review 1797840367): a DM map with no kill keeps no step, no "kept" and leaves
the session's first-shot figures, and the review line names it "not judged: 0 kills"."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from coach import dmdrill, dmmaps, dmnokill, dmstep, inputs
from tests.test_ctl_inputs import log
from tests.test_dmmaps import judge, s

DM = {"drill": "dm", "mode": "deathmatch"}
ONE_KILL = [s(100, 0), s(109, 1)]  # GSI: a kill at t=109
# review 1797840367: map 1 with his 9 kills, then map 2, 60 s of clicks and no kill
MAPS = [s(0, 0), s(300, 9, hs=8), s(305, 9, "gameover"), s(320, 0), s(380, 0)]


def test_a_map_without_a_kill() -> None:
    assert dmnokill.none({"kills": 0}) and not dmnokill.none({"kills": 1})
    assert not dmnokill.none({}) and not dmnokill.none({"kills": None})  # no count: judged as before
    assert dmnokill.line([{"kills": 3}, {"kills": 0}]) == "; not judged: 0 kills on map 2"
    assert dmnokill.line([{"kills": 0}, {"kills": 0}]) == "; not judged: 0 kills on maps 1, 2"
    assert dmnokill.line([{"kills": 1}]) == ""


def test_it_keeps_no_step_and_passes_the_target_on() -> None:
    maps = [{"min": 10.0, "first_shots": 50, "moving_pct": 30.0, "kills": 9},
            {"min": 1.0, "first_shots": 39, "moving_pct": 0.0, "kills": 0},
            {"min": 10.0, "first_shots": 50, "moving_pct": 24.0, "kills": 5}]
    dmstep.mark(maps, {}, [], False)
    assert [(m["target"], m["step_kept"]) for m in maps] == [(25, False), (25, None), (25, True)]


def _window(shots: list, seen: list) -> object:
    def window(logs: list, w: list, samples: list, out: list, stop_at: dict, moved_at: dict, dead: list | None = None) -> dict:
        seen.append(w)
        return dmmaps.first([x for x in shots if any(lo <= x[0] <= hi for lo, hi in w)])
    return window


def test_the_session_is_judged_on_the_maps_with_a_kill(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    shots = [(240.0 + t, "moving" if t < 24 else "counter") for t in range(50)]  # map 1: 24 of 50 moving
    shots += [(330.0 + t, "still") for t in range(39)]  # map 2: 39 first shots, none moving, no kill
    seen: list = []
    monkeypatch.setattr(dmnokill, "dmshots", SimpleNamespace(first=_window(shots, seen)))  # the re-measure only
    r = judge(MAPS, [(0, 305), (320, 380)], shots, tmp_path, monkeypatch, a=DM)
    assert seen == [[(0, 305)]]  # measured again over map 1 only
    m2 = r["maps"][1]
    assert (m2["kills"], m2["first_shots"], m2["moving_pct"], m2["kept"], m2["step_kept"]) == (0, 39, 0.0, None, None)
    assert (r["moving_pct"], r["first_shots"]) == (48.0, 50)  # not 27 % over both maps
    mv = next(c for c in r["checks"] if c["what"] == dmdrill.MOVING_CHECK)
    assert (mv["value"], mv["ok"]) == (48.0, False)
    said = dmdrill.report(r)
    assert "; maps kept 0/1: 48 % moving; not judged: 0 kills on map 2; map 1 by halves (" in said
    assert said.endswith("; steps kept AK 0/1 (≤ 25 %)")
    every = judge(MAPS[:3] + [s(320, 0), s(380, 2)], [(0, 305), (320, 380)], shots, tmp_path, monkeypatch, a=DM)
    assert len(seen) == 1 and every["moving_pct"] == round(100 * 24 / 89, 1)  # a kill on each: as before
    hs = judge(MAPS, [(0, 305), (320, 380)], shots, tmp_path, monkeypatch, a=DM, rule="hs")
    assert len(seen) == 1 and dmmaps.line(hs).startswith("; maps kept 1/1: 89 % hs; not judged: 0 kills on map 2; map 1 by halves (")


def test_no_map_with_a_kill_leaves_nothing_measured() -> None:
    f = {"first_shots": 39, "moving_pct": 0.0}
    assert dmnokill.first(f, [{"kills": 0}], [], [(0, 60)], []) == {}
    assert dmnokill.first(f, [{"kills": 2}], [], [(0, 60)], []) is f


def test_the_real_input_log_measured_again(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = ["1000,k+,a,,", "1200,k-,a,,", "1240,b+,1,,", "4000,b+,1,,"]  # map 1: moving; map 2: still
    p = log(lines, "# anchor unix=100.000 xtime=0\n")
    ss = [s(100, 0), s(102, 1), s(102.5, 1, "gameover"), s(103, 0), s(105, 0)]
    f = inputs.analyze_log_window([p], [(100, 102.5), (103, 105)], [], inputs.FAST_RELEASE_MS)
    assert f is not None and (f["first_shots"], f["moving_pct"]) == (2, 50.0)
    again = dmnokill.first(f, [{"kills": 1}, {"kills": 0}], ss, [(100, 102.5), (103, 105)], [p])
    assert (again["first_shots"], again["moving_pct"], again["moving_ad_pct"]) == (1, 100.0, 100.0)
