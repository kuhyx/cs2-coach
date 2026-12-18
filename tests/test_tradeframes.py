"""The trade drill's review frames from its cue and first shot, never a death cam (review
1797606066): coach.tradeframes, coach.drillframes and reviewframes' gap."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from test_sessionreview import ANSWER, REC, T0, env  # noqa: F401  (the fixture)

from coach import drillframes as D
from coach import reviewframes as R
from coach import sessionreview as S
from coach import tradeframes as TF


def rep(end: float, result: str, secs: float = 5.0, hits: int = 0, spot: int = 1) -> dict:
    """A TradeDrill row: the cue at end - secs."""
    return {"t": end, "secs": secs, "cue_s": 1.5, "spot": spot, "label": f"S{spot}", "result": result,
            "traded": result == "traded", "my_hits": hits, "map": "de_dust2"}


def test_cue_and_first_shot_inside_the_rep() -> None:
    rows = [rep(105, "missed_unseen"),          # no shot: tier 0, the cue frame only
            rep(112, "lost", 2.0, hits=1),      # a loss with a hit: tier 1, cue and shot
            rep(120, "traded", 3.0, hits=1),    # the rest: tier 2
            rep(130, "missed", hits=0),         # a miss he shot in: tier 2
            {"t": 140, "event": "complete"}, {"t": 150, "traded": False, "secs": None}]  # no reps
    firsts = [(99.0, "still"), (106.0, "still"), (110.5, "still"), (111.0, "moving"), (116.5, "still"),
              (117.2, "still"), (117.4, "still"), (126.0, "still"), (127.0, "still")]
    guns = [[90.0, "weapon_ak47"], [117.0, "weapon_knife"], [117.3, "weapon_ak47"]]
    evs = TF.events(rows, firsts, guns)
    assert [(round(e["u"], 2), e["tier"]) for e in evs] == [
        (100.3, 0), (110.3, 1), (110.5, 1), (117.3, 2), (117.4, 2), (125.3, 2), (126.0, 2)]
    assert evs[0]["at"] == "his crosshair 0.3 s after the cue, the killer just up, spot 1 (S1), missed_unseen, 0 hits: " \
                           "a miss with no shot"
    assert evs[2]["at"] == "his first shot, 0.50 s after the cue, spot 1 (S1), lost, 1 hit: a loss with hits"
    assert evs[4]["at"].endswith("traded, 1 hit") and all(e["lead"] == 0.0 for e in evs)  # a knife swing skipped
    assert TF.events([], []) == [] and TF.reps(rows[4:]) == []


def test_misses_take_half_unless_the_rest_leave_more() -> None:
    misses = [rep(100.0 + 10 * k, "missed") for k in range(12)]
    losses = [rep(300.0 + 10 * k, "lost", 2.0, hits=1) for k in range(5)]
    firsts = [(299.0 + 10 * k, "still") for k in range(5)]
    evs = TF.events(misses + losses, firsts)
    assert len(evs) == R.FRAMES and sum(e["tier"] == 0 for e in evs) == 6  # 6 misses, 3 losses' pairs
    assert [round(e["u"]) for e in evs if e["tier"] == 0] == [105, 125, 145, 165, 185, 205]  # spread over them
    few = TF.events(misses + losses[:1], firsts)
    assert sum(e["tier"] == 0 for e in few) == 10 and len(few) == R.FRAMES
    assert len(TF.events(misses, [], n=3)) == 3
    assert TF._fit([[{}, {}]], 1) == []  # a pair never split


def test_deaths_only_inside_a_rep() -> None:
    rows = [rep(103.0, "lost", 3.0), rep(110.0, "missed")]
    assert TF.deaths(rows, [99.0, 100.0, 103.5, 104.5, 107.0, "x"]) == [100.0, 103.5, 107.0]
    assert TF.deaths(rows, None) is None


def test_plan_by_drill() -> None:
    ev = {"deaths_t": [103.5, 108.0], "guns_t": None}
    trade = D.plan({"drill": "trade", "rows": [rep(103.0, "lost", 3.0)], "evidence": ev}, [])
    assert trade == {"deaths": [103.5], "evs": TF.events([rep(103.0, "lost", 3.0)], []), "spread": False,
                     "gap": TF.GAP_S, "reps": []}  # no "weapon" in these rows
    old = D.plan({"drill": "trade", "evidence": ev}, [])  # no rows: the old moments
    assert old == {"deaths": ev["deaths_t"], "evs": None, "spread": True, "gap": R.GAP_S, "reps": []}
    assert D.plan({"drill": "nades"}, [])["evs"] == [] and D.plan({"drill": "nades"}, [])["spread"] is True


def test_gap_keeps_cue_and_shot_apart(tmp_path: Path, monkeypatch) -> None:
    mkv = tmp_path / "2026-12-18_160129_trade.mkv"
    mkv.write_bytes(b"")
    start = R.video_start(mkv, 600.0)
    monkeypatch.setattr(R, "grab", lambda mkv, t, f: True)
    evs = [{"u": start + 50.3, "lead": 0.0, "at": "cue", "tier": 0}, {"u": start + 50.8, "lead": 0.0, "at": "shot", "tier": 0}]
    assert len(R.frames(mkv, tmp_path / "f", 600.0, [], evs=evs, spread=False)) == 1
    assert len(R.frames(mkv, tmp_path / "f", 600.0, [], evs=evs, spread=False, gap=TF.GAP_S)) == 2


def test_review_of_a_trade_session(env: Path, monkeypatch) -> None:  # noqa: F811
    grabs: list[tuple] = []
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(a + (k,)) or [])
    monkeypatch.setattr(S.reviewframes, "duration", lambda v: 600.0)
    rows = [rep(T0 + 50, "lost", 3.0, hits=1)]
    ev = {"deaths_t": [T0 + 50.2, T0 + 80], "wins": [[T0, T0 + 600]]}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(ANSWER))):
        S.review(REC | {"drill": "trade", "rows": rows, "evidence": ev})
    assert grabs[0][4] == [T0 + 50.2]  # the death outside every rep dropped
    assert grabs[0][-1]["evs"] == TF.events(rows, []) and grabs[0][-1]["gap"] == TF.GAP_S
    assert grabs[0][-1]["spread"] is False
