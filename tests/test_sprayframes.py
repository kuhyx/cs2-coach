"""coach.sprayframes: the spray drill's review frames on Recoil Master, at his sprays, not at
first shots (idea 1797775445-4)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest
from test_rmladder import T0, inputs, result
from test_sessionreview import ANSWER, env  # noqa: F401  (the fixture)

from coach import drillframes
from coach import rmladder as RM
from coach import sessionreview as S
from coach import sprayframes as SF

RM_REC = {"drill": "spray", "map": "recoil_master", "date": "2026-12-20", "started": T0, "ended": T0 + 300, "rows": []}


def spray(t: float, gun: str | None, bt: int | None, hit: int, fired: int, **kw: object) -> dict:
    return {"t": t, "gun": gun, "bt": bt, "in": hit, "of": fired, "inner": None, "outer": None, "hold_s": None} | kw


def test_on_and_note() -> None:
    assert SF.on(RM_REC) and SF.note(RM_REC) == SF.NOTE
    assert not SF.on(RM_REC | {"map": "de_mirage"}) and SF.note(RM_REC | {"drill": "dm"}) is None
    assert drillframes.note is SF.note


def test_worst_and_best_rifle_spray_of_each_gun_and_bullet_time() -> None:
    rs = [spray(10, "ak47", 50, 30, 30, u=10.5), spray(20, "ak47", 50, 12, 30, u=20.4, inner=10, outer=2),
          spray(30, "ak47", 50, 30, 30, u=30.5), spray(40, "m4a1", 10, 28, 30, u=40.5),
          spray(50, "deagle", None, 3, 7, u=50.5), spray(60, "knife", None, 0, 5, u=60.5),
          spray(70, None, None, 5, 6, u=70.5)]
    evs = SF.events(rs)
    assert [(e["u"], e["tier"], e["lead"]) for e in evs] == [(20.4, 0, -0.5), (30.5, 1, -0.5), (40.5, 0, -0.5),
                                                             (70.5, 0, -0.5)]  # no Deagle, no knife
    assert evs[0]["at"].startswith("0.5 s after his spray: AK-47, bullet time 50%, 12|30 hits|fired, inner 10, outer 2; "
                                   "the worst of his 3 at this gun and bullet time")
    assert "the best of his 3" in evs[1]["at"] and "yellow board counts shots, not hits" in evs[1]["at"]
    assert evs[2]["at"].startswith("0.5 s after his spray: M4A4, bullet time 10%, 28|30 hits|fired; his only spray")
    assert evs[3]["at"].startswith("0.5 s after his spray: gun ?, bullet time ?%, 5|6")


def best(*rs: dict) -> list[float]:
    """The "u" of the best still of these sprays (events' tier 1), [] without one."""
    return [e["u"] for e in SF.events([r | {"u": r["t"]} for r in rs]) if e["tier"]]


def test_best_is_a_full_magazine_with_the_most_inner_hits_never_more_hits_than_bullets() -> None:
    """Idea 1798652118-5: his AK at 50% on 30 Dec had the 29/26 as its best."""
    worst, over = spray(1, "ak47", 50, 11, 16, inner=9), spray(2, "ak47", 50, 29, 26, inner=20)
    full = [spray(3, "ak47", 50, 30, 30, inner=30), spray(4, "ak47", 50, 30, 30, inner=26)]
    short = spray(5, "ak47", 50, 26, 26, inner=26)
    assert best(worst, over, *full, short) == [3]  # not the 29/26, not the later 30/30, not the short one
    assert best(worst, spray(6, "ak47", 50, 27, 30, inner=20), short) == [6]  # the whole magazine first
    assert best(worst, over, short, spray(7, "ak47", 50, 26, 28, inner=26)) == [5]  # none full: the most hits
    assert best(worst, spray(8, "ak47", 50, 30, 30), spray(9, "ak47", 50, 30, 30)) == [9]  # an old row: no ring
    assert best(worst, over) == [] == best(over)
    m4 = [spray(t, "m4a1_silencer", 50, 20, 20, inner=i) for t, i in ((1, 20), (2, 17), (3, 19))]
    assert best(*m4) == [3]  # all clean: the first one is the worst still, so not this one too


def test_sprays_from_the_logs_at_their_release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 30, 30, 30) + result(40, 0, 2) + result(70, 30, 30, 28)))
    monkeypatch.setattr(RM, "log_files", lambda since: [log])
    ins = [inputs(tmp_path / "i.csv.gz", [(3.6, 29.8), (38.5, 39.0), (43.0, 69.7), (500.0, 503.0)])]
    rec = RM_REC | {"evidence": {"guns_t": [[T0, "weapon_ak47"]]}}
    rs, hs = SF.sprays(rec, ins)
    assert [(r["t"] - T0, round(r["u"] - T0, 2), r["in"]) for r in rs] == [(30, 29.8, 30), (70, 69.7, 30)]  # no tap
    assert len(hs) == 3  # the hold after the session is not his
    saved = {"wins": [[T0, T0 + 100]], "log": {"sprays": [spray(T0 + 30, "ak47", 10, 29, 30, hold_s=26.2)]}}
    rs, _ = SF.sprays(RM_REC | {"evidence": saved}, ins)
    assert [round(r["u"] - T0, 2) for r in rs] == [29.8]  # the saved row, its hold's release
    saved["log"]["sprays"][0]["hold_s"] = 9.0
    assert [r["u"] - T0 for r in SF.sprays(RM_REC | {"evidence": saved}, ins)[0]] == [30.5]  # no hold: the line + 0.5 s


def test_holds_without_logged_sprays() -> None:
    guns = [[T0, "weapon_ak47"], [T0 + 50, "weapon_deagle"]]
    evs = SF.holds([(T0 + 1, T0 + 3.5), (T0 + 10, T0 + 10.4), (T0 + 51, T0 + 54)], guns)
    assert [(e["u"] - T0, e["tier"]) for e in evs] == [(3.5, 0)]
    assert evs[0]["at"] == "0.5 s after his spray: AK-47, mouse1 held 2.50 s (no hits logged)"


def test_plan_spreads_only_without_a_spray(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(S, "INPUTS", env / "inputs")
    (env / "inputs").mkdir()
    inputs(env / "inputs" / "i.csv.gz", [(3.6, 29.8)])
    rec = RM_REC | {"evidence": {"guns_t": [[T0, "weapon_ak47"]]}}
    p = drillframes.plan(rec, [])
    assert (len(p["evs"]), p["spread"], p["deaths"], p["reps"]) == (1, False, None, [])  # its hold
    assert drillframes.plan(rec | {"evidence": {"guns_t": [[T0, "weapon_knife"]]}}, [])["spread"] is True


def test_review_on_recoil_master_has_no_first_shots(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    grabs: list[dict] = []
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(k) or [])
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: 600.0)
    ev = {"guns_t": [[T0, "weapon_ak47"]], "wins": [[T0, T0 + 300]], "on_map_min": 5,
          "log": {"sprays": [spray(T0 + 30, "ak47", 25, 29, 30)]}}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        S.review(RM_REC | {"evidence": ev})
    assert [e["u"] - T0 for e in grabs[0]["evs"]] == [30.5] and grabs[0]["spread"] is False
    assert '"first_shots": null' in ask.call_args[0][0] and SF.NOTE in ask.call_args[0][0]
