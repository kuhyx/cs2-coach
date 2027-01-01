"""A duel drill's review frames from its rep rows (review 1797601184): coach.repframes, and
reviewframes taking only them, no frames spread over the video."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from test_sessionreview import ANSWER, REC, T0, env  # noqa: F401  (the fixture)

from coach import repframes as RF
from coach import reviewframes as R
from coach import sessionreview as S


def rep(t: float, won: bool | None, spot: int = 1, secs: float = 4.0, **kw: object) -> dict:
    return {"t": t, "secs": secs, "won": won, "spot": spot, "map": "de_dust2", "label": f"S{spot}",
            "result": "won" if won else "lost"} | kw


def test_tiers_at_each_reps_first_shot_no_knife() -> None:
    rows = [rep(110, True, stop="moving", head_first=False),   # moving wins over body-first
            rep(120, False),                                    # a loss he fired in
            rep(130, True, head_first=False),                   # body-first win
            rep(140, True, head_first=True),                    # a clean win: no frame
            rep(150, False, spot=2),                            # a loss, no shot in it
            rep(160, False, spot=3),                            # only a knife swing in it
            {"t": 170, "event": "timeup"}, {"t": 180, "won": True}]  # no duels
    firsts = [(100.0, "moving"), (107.0, "moving"), (108.0, "counter"), (117.5, "still"), (126.5, "release"),
              (137.0, "still"), (157.0, "still"), (158.0, "moving")]
    guns = [[90.0, "weapon_ak47"], [156.0, "weapon_knife_t"], [159.0, "weapon_ak47"]]
    evs = RF.events(rows, firsts, guns)
    assert [(e["u"], e["tier"], e["lead"]) for e in evs] == [(107.0, 0, R.LEAD_S), (117.5, 1, 0.0), (126.5, 2, 0.0),
                                                             (120.0, 3, R.DEATH_LEAD_S)]  # under 4: a death
    assert evs[0]["at"] == "his first shot, moving: spot 1 (S1), won"  # (spots 1, 2, 3 lost once each: the first)
    assert len(RF.events(rows[:2] + [rep(190, False), rep(200, False, spot=2)], [(117.5, "still")])) == 3
    fill = RF.events([rep(120, False), rep(150, False, spot=2), rep(160, False, spot=2)], [(117.5, "still")])
    assert [(e["u"], e["tier"]) for e in fill] == [(117.5, 1), (150.0, 3), (160.0, 3)]
    assert fill[1]["lead"] == R.DEATH_LEAD_S and fill[1]["at"].startswith("his death at his most-lost spot (2 losses)")
    many = RF.events([rep(100.0 + 10 * k, False) for k in range(6)], [])
    assert [e["u"] for e in many] == [100.0, 110.0, 120.0, 130.0]  # deaths only up to MIN
    framed = RF.events([rep(120, False), rep(130, False)], [(117.5, "still")])
    assert [(e["u"], e["tier"]) for e in framed] == [(117.5, 1), (130.0, 3), (120.0, 3)]  # an unframed rep's first
    assert RF.events([rep(120, True, head_first=True)], []) == []
    assert RF.events([{"spot": 1}, {"t": 1, "secs": 2}], [(1.5, "still")]) is None  # no duels: the old moments
    assert RF.first(rep(120, False), [(117.0, "still")], None) == 117.0  # no GSI guns: none skipped


def test_frames_take_only_the_reps(tmp_path: Path, monkeypatch) -> None:
    mkv = tmp_path / "2026-12-18_120000_peeks.mkv"
    mkv.write_bytes(b"")
    start = R.video_start(mkv, 600.0)
    monkeypatch.setattr(R, "grab", lambda mkv, t, f: True)
    evs = [{"u": start + 50, "lead": 0.0, "at": "a", "tier": 1}]
    assert [s["t"] for s in R.frames(mkv, tmp_path / "f", 600.0, [], evs=evs, spread=False)] == [50.0]
    assert len(R.frames(mkv, tmp_path / "f", 600.0, [], evs=evs)) == R.FRAMES  # spread ones fill the rest
    assert R.pick([], None, 600.0, spread=False) == []


def test_review_of_a_duel_session_takes_its_reps(env: Path, monkeypatch) -> None:  # noqa: F811
    grabs: list[dict] = []
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(k) or [])
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: 600.0)
    rows = [rep(T0 + 50, False, speed=180.2, limit=73.1, moving=True, stop="moving")]
    ev = {"guns_t": [[T0, "weapon_ak47"]], "wins": [[T0, T0 + 600]]}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))) as ask:
        S.review(REC | {"drill": "peeks", "rows": rows, "evidence": ev})
    assert grabs[0]["evs"] == RF.events(rows, [], ev["guns_t"]) and grabs[0]["spread"] is False  # no log: its death
    assert '"speed": 180.2, "limit": 73.1, "moving": true, "stop": "moving"' in ask.call_args[0][0]  # rows kept whole


def test_a_rows_logged_first_shot_takes_the_frame_and_the_press_at_it() -> None:
    rows = [rep(110, True, stop="counter", head_first=False, first_shot_t=3.0),   # 109: an earlier press at 107
            rep(120, False, stop="release", stop_ms=90, first_shot_t=2.0),        # 118: no press within 0.15 s
            rep(130, False, first_shot_t=None)]                                   # null: the first press, as before
    firsts = [(107.0, "still"), (108.9, "counter"), (118.4, "still"), (127.0, "still")]
    evs = RF.events(rows, firsts)
    assert [e["u"] for e in evs[:3]] == [109.0, 118.0, 127.0]
    assert evs[0]["logged"] == {"u": 109.0, "press": 108.9, "stop": "counter", "stop_ms": None}
    assert evs[1]["logged"] == {"u": 118.0, "press": None, "stop": "release", "stop_ms": 90}
    assert "logged" not in evs[2]


def test_frames_label_a_logged_shot_by_its_press_else_by_its_row(tmp_path: Path, monkeypatch) -> None:
    mkv = tmp_path / "2026-12-18_120000_peeks.mkv"
    mkv.write_bytes(b"")
    start = R.video_start(mkv, 600.0)
    monkeypatch.setattr(R, "grab", lambda mkv, t, f: True)
    asked: list[list[float]] = []
    monkeypatch.setattr(R, "held", lambda logs, times: asked.append(times) or ["d"] * len(times))
    rows = [rep(start + 50, False, stop="counter", first_shot_t=3.0),
            rep(start + 80, False, stop="release", stop_ms=90, first_shot_t=2.0)]
    firsts = [(start + 47, "still"), (start + 48.9, "counter"), (start + 78.4, "still")]
    evs = RF.events(rows, firsts)[:2]
    out = R.frames(mkv, tmp_path / "f", 600.0, firsts, logs=[mkv], stops={firsts[1][0]: 70},
                   evs=evs, spread=False)
    assert [s["t"] for s in out] == [49.0, 78.0]  # at the logged shot, not at the press
    assert asked == [[firsts[1][0], evs[1]["u"]]]  # keys at the press, without one at the shot
    assert [(s["shot"]["t"], s["shot"]["class"], s["shot"]["stop_to_shot_ms"]) for s in out] == [
        (48.9, "counter", 70), (78.0, "release", 90)]
    unlogged = R.frames(mkv, tmp_path / "f", 600.0, [], evs=RF.events(rows, [])[:2], spread=False)
    assert [s["shot"]["class"] for s in unlogged] == ["counter", "release"]  # no input log: the rows'
