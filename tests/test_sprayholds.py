"""coach.sprayholds: Recoil Master's review counts his rifle sprays per gun, no movement stats
(idea 1797789708-2)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest
from test_rmladder import SPRAY, T0, inputs, result
from test_sessionreview import ANSWER, env  # noqa: F401  (the fixture)
from test_sprayframes import RM_REC, spray

from coach import drillframes, history, rmactive, rmgun
from coach import rmladder as R
from coach import session_math as SM
from coach import sessionreview as S
from coach import sprayholds as SH

GUNS = [[T0, "weapon_ak47"], [T0 + 20, "weapon_knife_t"], [T0 + 30, "weapon_m4a1"], [T0 + 50, "weapon_deagle"]]


def test_count_per_rifle_from_guns_t() -> None:
    hs = [(T0 + 1, T0 + 3.0), (T0 + 5, T0 + 6.0), (T0 + 8, T0 + 8.5),  # AK-47: 2 sprays, a burst
          (T0 + 21, T0 + 22), (T0 + 31, T0 + 32), (T0 + 51, T0 + 52), (T0 - 5, T0 - 4)]
    out = SH.count(hs, GUNS)
    assert out["guns"] == {"AK-47": {"sprays": 2, "median_hold_s": 1.5}, "M4A4": {"sprays": 1, "median_hold_s": 1.0}}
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
    inputs(env / "inputs" / "i.csv.gz", [(3.0, 5.0), (21.0, 21.1), (22.0, 23.0)])  # AK spray, knife clicks
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    ev = {"guns_t": GUNS, "wins": [[T0, T0 + 300]], "on_map_min": 5}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        S.review(RM_REC | {"evidence": ev})
    p = ask.call_args[0][0]
    assert '"first_shots": null' in p and "still_pct" not in p and "moving_pct" not in p
    assert '"rifle_sprays": {"note": ' in p and '"guns": {"AK-47": {"sprays": 1, "median_hold_s": 2.0}}, "not_rifle": 1' in p
    assert '"hits": {}, "not_full": 0' in p and '"rungs": {' not in p  # no spray printed; a record from before the rungs


def test_hits_per_gun_and_bullet_time() -> None:
    ak = [29, 28, 27, 26, 0, 30, 31, 30, 29, 30]  # 31/30: the map's own miscount, a clean one
    rs = [spray(i, "ak47", 50, n, 30, inner=min(n, 30) - (n > 9)) for i, n in enumerate(ak)]
    rs += [spray(20, "ak47", 25, 7, 7), spray(21, "deagle", None, 7, 7),  # a part of a magazine; no rifle
           spray(22, "m4a1_silencer", 10, 20, 20), spray(23, None, None, 20, 20, inner=20)]
    out = SH.hits(rs)
    assert out["hits"]["AK-47 50%"] == {
        "full": 10, "clean": 4, "missed_by": {"1": 2, "2": 1, "3": 1, "4+": 2}, "inner_pct": 83.3,
        "first_5_clean": 0, "last_15_clean": 4, "longest_clean_run": 3}
    assert out["hits"]["M4A1-S 10%"] == {
        "full": 1, "clean": 1, "missed_by": {"1": 0, "2": 0, "3": 0, "4+": 0}, "inner_pct": None,
        "first_5_clean": 1, "last_15_clean": 1, "longest_clean_run": 1}
    assert list(out["hits"]) == ["AK-47 50%", "M4A1-S 10%", "gun ? ?%"] and out["not_full"] == 1
    many = SH.hits([spray(i, "ak47", 50, 30 if i < 4 or i > 9 else 29, 30) for i in range(24)])["hits"]["AK-47 50%"]
    assert (many["first_5_clean"], many["last_15_clean"], many["longest_clean_run"]) == (4, 14, 14)


def test_clean_sprays_per_length_he_set() -> None:
    rs = [spray(i, "ak47", 50, n, of, length=ln) for i, (n, of, ln) in enumerate(
        [(24, 24, 24), (25, 24, 24), (23, 24, 24), (26, 28, 28), (11, 16, 28), (30, 30, 30)])]  # 11/16: let go early
    rs += [spray(9, "m4a1_silencer", 50, 18, 18, length=18), spray(10, "ak47", 50, 24, 24),  # a row from before lengths
           spray(11, None, None, 7, 7, length=None)]
    out = SH.hits(rs)
    assert out["by_length"] == {"AK-47 50% 24": "2/3", "AK-47 50% 28": "0/1", "M4A1-S 50% 18": "1/1"}
    assert out["not_full"] == 8 and out["hits"]["AK-47 50%"]["full"] == 1


def test_rungs_and_board_changes() -> None:
    click = {"t": 0, "of": 0}  # a button hit: the map prints nothing (coach.rmladder.board)
    full, m4 = spray(0, "ak47", 50, 30, 30), spray(0, "m4a1", 10, 29, 30)
    rs = [click, full, full, click, click, full, spray(0, "ak47", None, 0, 1), m4,  # 2: the two clicks are one change
          spray(0, "ak47", None, 3, 3), full, full | {"off": 1}, full | {"off": 0}, full | {"off": None},  # a burst: no
          spray(0, "ak47", 25, 7, 7, off=2), full]  # changed before the short spray: the next full one is the first
    lg = {"ladder": {"ak47": 14, "m4a1": 12, "m4a1_silencer": 12}, "next": "AK-47 50% mode 3, dot 2"}
    assert SH.rungs(rs, {"ak47": 12, "m4a1": 12}, lg) == {
        "before": {"AK-47": 12, "M4A4": 12, "M4A1-S": 0}, "after": {"AK-47": 14, "M4A4": 12, "M4A1-S": 12},
        "next": "AK-47 50% mode 3, dot 2", "board_changes": {"AK-47 50%": 3, "M4A4 10%": 1}}


def test_a_session_keeps_its_rungs_and_the_brief_has_them_with_the_hits(
        env: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 30, 30, 30) + result(70, 30, 30, 28) + result(99, 29, 30, 27)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    monkeypatch.setattr(rmactive, "samples", lambda: [{"t": T0, "activity": "playing"}])
    monkeypatch.setattr(S, "INPUTS", env / "inputs")
    (env / "inputs").mkdir()
    ins = [inputs(env / "inputs" / "i.csv.gz", [(3.6, 29.8), (35.0, 35.07), (43.0, 69.7), (72.0, 98.5)])]
    rmgun.save(SPRAY, {"log": {"ladder": {"ak47": 1, "m4a1": 0, "m4a1_silencer": 0}}})
    ev = {"guns_t": GUNS[:1], "kills": 0, "need_min": 1, "seen_map": True, "wins": [[T0, T0 + 100]]}
    assert SM.score(SPRAY, ins, [(T0, T0 + 100)], 100, ev) == 3
    kept = json.loads(json.dumps({k: ev[k] for k in history.KEEP if k in ev}))
    b = SH.brief(RM_REC | {"evidence": kept})["rifle_sprays"]
    assert b["rungs"] == {"before": {"AK-47": 1, "M4A4": 0, "M4A1-S": 0}, "after": {"AK-47": 3, "M4A4": 0, "M4A1-S": 0},
                          "next": "AK-47 10% mode 3, dot 1", "board_changes": {"AK-47 10%": 1}}
    assert b["guns"]["AK-47"]["sprays"] == 3 and b["hits_note"] == SH.HITS
    assert b["hits"]["AK-47 10%"]["missed_by"]["1"] == 1 and b["hits"]["AK-47 10%"]["inner_pct"] == 94.4
