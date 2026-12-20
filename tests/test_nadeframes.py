"""coach.nadeframes: the lineups drill's review frames at the release and the burst (review
1797595598: 3 of 12 spread frames wasted, none of his crosshair at a missed first throw's release)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest
from test_reviewframes import START, mkv  # noqa: F401  (the fixture)
from test_sessionreview import ANSWER, REC, env  # noqa: F401  (the fixture)

from coach import nadeframes as N
from coach import reviewframes as R
from coach import sessionreview as S


def row(spot: int, t: float, first: bool = False, result: str = "missed", view: str = "blind", **k: object) -> dict:
    return {"t": t, "spot": spot, "label": f"S{spot}", "first": first, "view": view, "result": result,
            "landed": result == "landed", "land": [1.0, 2.0, 3.0], "dist": 170.4 if result == "missed" else 3.9,
            "why": "9.3° down" if result == "missed" else None, "release_t": t - 1.5} | k


def test_release_and_burst_of_a_missed_first_throw_labelled() -> None:
    ev = N.events([row(4, 100.0, first=True)])
    assert ev == [{"u": 98.5, "lead": 0.1, "tier": 0,
                   "at": "his crosshair 0.1 s before the release, spot 4 (S4), try 1 (blind): missed 170 u off, 9.3° down"},
                  {"u": 100.0, "lead": -0.5, "tier": 0, "clear_s": 2.5,
                   "at": "the landing view 0.5 s after the burst, spot 4 (S4), try 1 (blind): missed 170 u off, 9.3° down"}]

    wrong = N.events([row(5, 100.0, first=True, result="wrong_lineup", why="you threw MID DOORS", dist=240.0)])   # coach.nadesets
    assert len(wrong) == 2 and wrong[1]["at"].endswith("try 1 (blind): wrong_lineup 240 u off, you threw MID DOORS")


def test_missed_first_throws_then_the_first_land_with_marks_per_spot() -> None:
    rows = [row(1, 10.0, first=True), row(1, 20.0, result="landed", view="hints"),
            row(1, 30.0, result="landed", view="hints"),                         # not its first land with marks
            row(2, 40.0, first=True, result="landed"),                           # a first land, no marks: none
            row(2, 50.0, result="landed", view="blind"),
            row(3, 60.0, first=True, how="stuck", land=None, release_t=None),    # stuck: no throw, no frame
            row(3, 70.0, result="landed", view="fade", dist=None, why=""),
            {"event": "complete"}, "junk", {"spot": 9}]
    ev = N.events(rows)
    assert [(e["u"], e["lead"]) for e in ev] == [(8.5, 0.1), (10.0, -0.5), (18.5, 0.1), (20.0, -0.5), (68.5, 0.1), (70.0, -0.5)]
    assert ev[2]["at"].endswith("spot 1 (S1), try 2 (hints): landed 4 u off")
    assert ev[4]["at"].endswith("spot 3 (S3), try 2 (fade): landed")   # its try number counts the stuck row


def test_old_rows_burst_only_and_the_misses_spread_over_the_session() -> None:
    old = [{k: v for k, v in row(s, 10.0 * s, first=True).items() if k != "release_t"} for s in range(1, 10)]
    old += [row(1, 95.0, result="landed", view="hints", release_t=None), row(7, 99.0, result="landed", view="hints")]
    ev = N.events(old)   # nine bursts, then spot 1's burst and spot 7's release and burst
    assert [e["u"] for e in ev] == [10.0 * s for s in range(1, 10)] + [95.0, 97.5, 99.0]
    many = [row(s, 10.0 * s, first=True) for s in range(1, 10)]   # 18 frames for 12: 6 throws, spread
    ev = N.events(many + [row(1, 95.0, result="landed", view="hints")])
    assert [e["u"] for e in ev[1::2]] == [10.0, 30.0, 40.0, 60.0, 70.0, 90.0] and len(ev) == 12
    assert N.events(many, n=1) == [] and N.events([]) == []   # not even one whole throw fits


def test_frames_take_the_drills_own_moments(mkv: Path, tmp_path: Path) -> None:  # noqa: F811
    seeks: list[float] = []
    evs = N.events([row(2, START + 101.5, first=True)])
    with mock.patch.object(R, "grab", side_effect=lambda m, t, f: seeks.append(t) or True):
        shots = R.frames(mkv, tmp_path / "f", 450.0, [(START + 57.1, "moving")], evs=evs, n=3)
    assert seeks == [75.0, 99.9, 102.0]   # a spread one, 0.1 s before the release, 0.5 s after the burst; not the shot
    assert shots[1]["at"].startswith("his crosshair") and shots[1]["shot"] is None  # no input log


def test_review_of_a_nade_session_passes_its_rows_moments(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    grabs: list[dict] = []
    monkeypatch.setattr(S, "brief", lambda rec, firsts, stops: {})
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(k) or [])
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: 600.0)
    rows = [row(1, REC["started"] + 50, first=True)]
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))):
        S.review(REC | {"drill": "nades", "rows": rows})
    assert grabs[0]["evs"] == N.events(rows) and len(grabs[0]["evs"]) == 2
