"""A frame's gun from its rep row, not GSI's (review 1797609737: two Under A frames said
weapon_ak47, GSI's lagging gun, while the screen and the row had weapon_usp_silencer):
coach.reviewframes.weapons and shot, coach.drillframes' reps and mismatch, the review's count."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from test_sessionreview import ANSWER, REC, T0, env  # noqa: F401  (the fixture)

from coach import drillframes as D
from coach import reviewframes as R
from coach import sessionreview as S

USP, AK = "weapon_usp_silencer", "weapon_ak47"


def test_weapons_are_the_rep_rows_spans() -> None:
    rows = [{"t": 110.0, "secs": 1.5, "weapon": USP}, {"t": 120, "secs": 2, "weapon": None},
            {"t": 130.0, "weapon": AK}, {"t": "x", "secs": 1.0, "weapon": AK}, {"event": "late_kill", "t": 131.0}]
    assert R.weapons(rows) == [(108.5, 110.0, USP)]


def test_shot_gun_from_the_row_inside_a_rep_else_gsi() -> None:
    guns = [[100.0, AK]]  # GSI still on the AK-47
    reps = [(108.5, 110.0, USP), (112.0, 113.0, AK)]
    lab = R.shot(109.0, 50.0, [(109.0, "still")], {}, None, None, guns, reps)
    assert (lab["gun"], lab["gun_gsi"]) == (USP, AK)  # the row's, GSI's differed
    assert "gun_gsi" not in R.shot(112.5, 50.0, [(112.5, "still")], {}, None, None, guns, reps)  # agreed
    out = R.shot(111.0, 50.0, [(111.0, "still")], {}, None, None, guns, reps)
    assert out["gun"] == AK and "gun_gsi" not in out  # between reps: GSI's
    assert R.shot(109.0, 50.0, [(109.0, "still")], {}, None, None, None, reps)["gun_gsi"] is None  # no GSI gun
    assert R.shot(109.0, 50.0, [(109.0, "still")], {}, None, None, guns)["gun"] == AK  # no reps given


def test_plan_reps_and_mismatch() -> None:
    rows = [{"t": 110.0, "secs": 1.5, "weapon": USP, "won": True}]
    assert D.plan({"drill": "peeks", "rows": rows}, [])["reps"] == [(108.5, 110.0, USP)]
    assert D.plan({"drill": "nades", "rows": rows}, [])["reps"] == [(108.5, 110.0, USP)]
    frames = [{"shot": {"gun": USP, "gun_gsi": AK}}, {"shot": {"gun": AK}}, {"shot": "no shot"}, {"shot": None}]
    assert D.mismatch(frames) == 1 and D.mismatch([]) == 0


def test_review_counts_the_mismatches(env: Path, monkeypatch) -> None:  # noqa: F811
    grabs: list[dict] = []
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: 600.0)
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(k) or [
        {"file": "f01.jpg", "shot": {"gun": USP, "gun_gsi": AK}}, {"file": "f02.jpg", "shot": "no shot"}])
    rows = [{"t": T0 + 50, "secs": 1.5, "traded": False, "result": "lost", "weapon": USP}]
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        S.review(REC | {"drill": "trade", "rows": rows, "evidence": {"guns_t": [[T0, AK]]}})
    assert grabs[0]["reps"] == [(T0 + 48.5, T0 + 50, USP)]
    assert '"frames_gun_mismatch": 1' in ask.call_args[0][0] and "gun (in a rep its row's)" in ask.call_args[0][0]
