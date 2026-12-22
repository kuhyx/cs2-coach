"""coach.sprayholds: Recoil Master's review counts his rifle sprays per gun, no movement stats
(idea 1797789708-2)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest
from test_rmladder import T0, inputs
from test_sessionreview import ANSWER, env  # noqa: F401  (the fixture)
from test_sprayframes import RM_REC

from coach import drillframes
from coach import sessionreview as S
from coach import sprayholds as SH

GUNS = [[T0, "weapon_ak47"], [T0 + 20, "weapon_knife_t"], [T0 + 30, "weapon_m4a1"], [T0 + 50, "weapon_deagle"]]


def test_count_per_rifle_from_guns_t() -> None:
    hs = [(T0 + 1, T0 + 3.0), (T0 + 5, T0 + 6.0), (T0 + 8, T0 + 8.1),  # AK-47: 2 sprays, a click
          (T0 + 21, T0 + 21.5), (T0 + 31, T0 + 31.3), (T0 + 51, T0 + 52), (T0 - 5, T0 - 4)]
    out = SH.count(hs, GUNS)
    assert out["guns"] == {"AK-47": {"sprays": 2, "median_hold_s": 1.5}, "M4A4": {"sprays": 1, "median_hold_s": 0.3}}
    assert out["not_rifle"] == 3 and out["note"] == SH.NOTE  # knife, Deagle, no gun read yet
    assert SH.count([], [])["guns"] == {}


def test_holds_inside_the_windows(tmp_path: Path) -> None:
    ins = [inputs(tmp_path / "i.csv.gz", [(3.0, 4.0), (40.0, 41.0), (200.0, 201.0)])]
    rec = RM_REC | {"evidence": {"wins": [[T0, T0 + 50]]}}
    assert [(a - T0, b - T0) for a, b in SH.holds(rec, ins)] == [(3.0, 4.0), (40.0, 41.0)]
    assert len(SH.holds(RM_REC, ins)) == 3  # no windows: the whole session


def test_brief_only_on_recoil_master(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(S, "INPUTS", env / "inputs")
    (env / "inputs").mkdir()
    inputs(env / "inputs" / "i.csv.gz", [(3.0, 4.0), (25.0, 26.0)])
    rec = RM_REC | {"evidence": {"guns_t": GUNS}}
    assert drillframes.brief(rec)["rifle_sprays"]["guns"] == {"AK-47": {"sprays": 1, "median_hold_s": 1.0}}
    assert SH.brief(RM_REC | {"map": "de_mirage"}) == {} and SH.brief({"drill": "dm"}) == {}
    assert drillframes.brief({"drill": "dm", "rows": []}) == {}


def test_review_on_recoil_master_reports_rifle_sprays(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(S, "INPUTS", env / "inputs")
    (env / "inputs").mkdir()
    inputs(env / "inputs" / "i.csv.gz", [(3.0, 5.0), (21.0, 21.1), (22.0, 22.5)])  # AK spray, knife clicks
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    ev = {"guns_t": GUNS, "wins": [[T0, T0 + 300]], "on_map_min": 5}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        S.review(RM_REC | {"evidence": ev})
    p = ask.call_args[0][0]
    assert '"first_shots": null' in p and "still_pct" not in p and "moving_pct" not in p
    assert '"rifle_sprays": {"note": ' in p and '"guns": {"AK-47": {"sprays": 1, "median_hold_s": 2.0}}, "not_rifle": 1' in p
