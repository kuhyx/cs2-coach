"""coach.matchidle: a match idle on its map ends as "no_input" (or "no_key_log"), with one fixed line instead of a
Claude review and no "Shorten the block" (review 1798138088: 10.6 min on Dust2, 0 active minutes, 0 shots, "dropped")."""
from __future__ import annotations

import json
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import claudegate, history, matchnoshow, review, reviewgate
from coach import matchidle as M
from coach import sessionreview as S

QUEUE = S.queue  # the real one: conftest fences S.queue per test
T0 = 1798138088.9032044
HANDS = [[1798138088.79, "weapon_c4"], [1798138125.26, "weapon_glock"], [1798138171.27, "weapon_c4"]]
# his row of 2026-12-24 (data/history.jsonl), its lists cut short
EV = {"elapsed_s": 726, "on_map_min": 10.6, "active_min": 0, "need_min": 20, "shots": 0, "need_shots": 10, "kills": 0,
      "hs": 0, "seen_map": True, "ok_time": False, "ok_shots": False, "verified": False, "score": None,
      "wins": [[1798138089, 1798138722]], "countable": False, "deaths_t": [1798138164.6, 1798138212.52], "kills_t": [],
      "guns_t": HANDS}
ACTIVE = {"drill": "match", "date": "2026-12-24", "started": T0, "map": "de_dust2", "server": None, "minutes": 20}


@pytest.fixture(autouse=True)
def videos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "videos"
    d.mkdir()
    monkeypatch.setattr(S, "VIDEOS", d)
    monkeypatch.setattr(history.time, "time", lambda: T0 + 726)  # the end the row gets
    return d


def end(tmp_path: Path, why: str = "dropped", drill: str = "match", **ev: object) -> dict:
    """The session ended through the real coach.history.record."""
    p = tmp_path / "active.json"
    p.write_text(json.dumps(ACTIVE | {"drill": drill}))
    row = history.record(p, why, lambda a: EV | ev)
    assert row is not None and history.load()[-1]["why"] == row["why"]
    return row


def queued(row: dict) -> tuple[bool, int, dict | None]:
    """(started, units started, the review file) of the real coach.sessionreview.queue."""
    with mock.patch.object(S.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
        ok = QUEUE(row)
    f = S.REVIEWS / f"{int(T0)}.json"
    return ok, run.call_count, json.loads(f.read_text()) if f.exists() else None


@pytest.mark.parametrize(("recorder", "why", "line"), [
    ("ok", "no_input", "Idle match: 10.6 min, no input"),
    ("silent", "no_input", "Idle match: 10.6 min, no input"),
    ("down", "no_key_log", "Match: 10.6 min, no key log and nothing else to review"),
    (None, "no_key_log", "Match: 10.6 min, no key log and nothing else to review")])  # his row: before "recorder"
def test_his_idle_match_gets_its_own_why_and_one_fixed_line(tmp_path: Path, recorder: str | None, why: str, line: str) -> None:
    row = end(tmp_path, **({"recorder": recorder} if recorder else {}))
    assert row["why"] == why
    started, units, f = queued(row)
    assert (started, units) == (False, 0)
    assert f == {"id": "1798138088", "drill": "match", "date": "2026-12-24", "started": T0, "status": "done",
                 "review": {"summary": line}, "made": T0 + 726}
    assert claudegate.held()[0] == [] and S.load()[0]["review"]["summary"] == line  # nothing left to resume


def test_only_a_dropped_match_idle_on_its_map(tmp_path: Path) -> None:
    ran = {"recorder": "ok"}
    assert end(tmp_path, on_map_min=3.0, **ran)["why"] == "no_input"
    for ev in ({"on_map_min": 2.9}, {"on_map_min": None}, {"active_min": 1}, {"active_min": None}, {"shots": 1}):
        assert end(tmp_path, **(ran | ev))["why"] == "dropped", ev
    assert end(tmp_path, seen_map=False, on_map_min=0, **ran)["why"] == "no_queue"  # coach.matchnoshow's
    assert [end(tmp_path, w, **ran)["why"] for w in ("match", "stale", "left_cs2")] == ["match", "stale", "left_cs2"]
    assert end(tmp_path, drill="spray", **ran)["why"] == "dropped"
    assert M.kind("match", None) is None


def test_a_dropped_match_with_a_little_play_is_still_reviewed(tmp_path: Path) -> None:
    started, units, f = queued(end(tmp_path, active_min=1, recorder="ok"))
    assert (started, units) == (True, 1) and f is not None and f["status"] == "pending"


@pytest.mark.parametrize("ev", [{"kills": 1}, {"guns_t": [*HANDS, [1798138180.0, "weapon_knife"]]}, 
                                {"kills": 2, "recorder": "silent"}, {"guns_t": [[1798138180.0, "weapon_ak47"]], "recorder": "silent"}])
def test_a_match_played_without_a_key_log_keeps_its_review(tmp_path: Path, ev: dict) -> None:
    row = end(tmp_path, **ev)
    assert row["why"] == "no_key_log"  # a kill or a rifle needs input, whatever the recorder says
    started, units, f = queued(row)
    assert (started, units) == (True, 1)
    assert f == {"id": "1798138088", "drill": "match", "date": "2026-12-24", "started": T0, "status": "pending"}


def test_its_own_video_is_something_to_review_another_drills_is_not(tmp_path: Path, videos: Path) -> None:
    row = end(tmp_path)
    stamp = time.strftime("%Y-%m-%d_%H%M%S", time.localtime(T0 + 2))
    (videos / f"{stamp}_flow.mkv").touch()
    assert not M.readable(row) and queued(row)[0] is False
    (videos / f"{stamp}_match.mkv").touch()
    assert M.readable(row) and queued(row)[0] is True
    assert queued(end(tmp_path, recorder="ok"))[0] is False  # idle for sure: a video of nobody playing


def test_no_advice_to_shorten_the_block(tmp_path: Path) -> None:
    d = {"id": "match", "name": "Match", "minutes": 20, "min_shots": 10}
    idle = [end(tmp_path, recorder="ok"), end(tmp_path)]
    assert [r["why"] for r in idle] == ["no_input", "no_key_log"]
    assert review._short(idle) == ([], None)
    assert review.drill(d, idle, []) == (["2 session(s) recorded: 1 no_input, 1 no_key_log"], [])
    assert any("Shorten the block" in p for p in review.drill(d, [r | {"why": "dropped"} for r in idle], [])[1])  # as it was
    assert matchnoshow.streak(idle, "2026-12-24") == 0  # it did reach its map


def test_no_fixed_line_for_any_other_session() -> None:
    assert M.line(None) is None and M.line({"drill": "match", "why": "dropped", "evidence": EV}) is None
    assert reviewgate.fixed({"drill": "spray", "why": "logged", "started": T0}, 60) is None
    assert M.line({"why": "no_input", "evidence": None}) == "Idle match: 0.0 min, no input"
