"""Review 1797514568-3: DM starts that never reached the map are queue retries, not sessions
(coach.dmretry), and Valve's DM warmup is no live time (coach.session_math.on_live)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import cs2ctl, dmdrill, dmretry, history, practice, review
from coach import session_math as sm

DAY = "2026-12-17"
DM = {"drill": "dm", "mode": "deathmatch"}


def _end(tmp: Path, ev: dict | None, why: str = "dropped", **kw: object) -> dict | None:
    p = tmp / "active.json"
    p.write_text(json.dumps({"drill": "dm", "date": DAY, "started": 1.0, "mode": "deathmatch", "minutes": 10} | kw))
    return history.record(p, why, lambda a: ev)  # type: ignore[arg-type,return-value]


def _retries() -> Path:
    return history.HISTORY.with_name(dmretry.RETRIES)


def test_short_drops_off_the_map_leave_no_line_and_ride_on_the_real_session(tmp_path: Path) -> None:
    for secs in (6, 75, 64, 31, 26):  # his five drops before session 1797514568
        assert _end(tmp_path, {"seen_map": False, "elapsed_s": secs}) is None
    assert history.load() == [] and json.loads(_retries().read_text()) == {"date": DAY, "n": 5, "s": 202, "q": {"none": 5}}
    row = _end(tmp_path, {"seen_map": True, "elapsed_s": 885, "verified": True}, "logged")
    assert row is not None and (row["queue_retries"], row["queue_retry_s"]) == (5, 202)
    assert [r.get("queue_retries") for r in history.load()] == [5] and not _retries().exists()
    row = _end(tmp_path, {"seen_map": True, "elapsed_s": 600}, "logged")  # taken once
    assert row is not None and "queue_retries" not in row


def test_long_or_unknown_waits_still_are_no_queue_lines(tmp_path: Path) -> None:
    _end(tmp_path, {"seen_map": False, "elapsed_s": 30})
    row = _end(tmp_path, {"seen_map": False, "elapsed_s": dmretry.RETRY_S})
    assert row is not None and (row["why"], row["queue_retries"]) == ("no_queue", 1)
    assert _end(tmp_path, {"seen_map": False})["why"] == "no_queue"  # type: ignore[index]
    assert _end(tmp_path, None) is not None  # no evidence: on record
    assert len(history.load()) == 3


def test_other_drills_and_other_days(tmp_path: Path) -> None:
    _end(tmp_path, {"seen_map": False, "elapsed_s": 10}, date="2026-12-16")
    _end(tmp_path, {"seen_map": False, "elapsed_s": 10})  # a new day starts over
    assert json.loads(_retries().read_text())["n"] == 1
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 10}, drill="strafe")["why"] == "dropped"  # type: ignore[index]
    assert _retries().exists()  # not a DM line: kept
    _retries().write_text(json.dumps({"date": "2026-12-16", "n": 2, "s": 9}))
    row = _end(tmp_path, {"seen_map": True, "elapsed_s": 600}, "logged")
    assert row is not None and "queue_retries" not in row and not _retries().exists()  # another day's: dropped


def test_a_bad_retries_file_or_disk_never_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _retries().write_text("[1]")
    _end(tmp_path, {"seen_map": False, "elapsed_s": 10})
    assert json.loads(_retries().read_text())["n"] == 1
    _retries().write_text("{")
    assert dmretry.pending(history.HISTORY) == {}
    monkeypatch.setattr(history, "HISTORY", tmp_path / "file" / "history.jsonl")
    (tmp_path / "file").write_text("not a dir")
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 10}) is None  # logged, not raised


def test_review_names_the_retries() -> None:
    h = [{"drill": "dm", "why": "logged", "queue_retries": 5, "queue_retry_s": 202, "evidence": {"verified": True}},
         {"drill": "dm", "why": "logged", "queue_retries": 1, "evidence": {"verified": True}}]
    facts, _ = review.drill({"id": "dm", "name": "DM"}, h, [])
    assert "6 queue retries before them (202 s), none recorded as a session" in facts


def _s(t: float, phase: str, kills: int, mode: str = "deathmatch") -> dict:
    return {"t": t, "mode": mode, "phase": phase, "me": True, "kills": kills, "rhs": 0, "gun": "weapon_ak47"}


# his session 1797514568: warmup first, then the live DM (kills reset as it goes live)
SAMPLES = [_s(0, "warmup", 0), _s(10, "warmup", 2), _s(20, "warmup", 3), _s(30, "live", 0), _s(40, "live", 1),
           _s(50, "live", 3)]


def test_warmup_is_no_live_time_nor_kills() -> None:
    assert sm.windows(DM, SAMPLES, now=55) == [(30, 55)]
    assert sm.kill_counts(DM, SAMPLES) == (3, 0)
    assert sum(c[0] for c in dmdrill.gun_kills(DM, SAMPLES).values()) == 3
    other = {"drill": "match", "modes": ["deathmatch"]}  # only DM drops it
    assert sm.windows(other, SAMPLES, now=55) == [(0, 55)] and sm.kill_counts(other, SAMPLES) == (6, 0)
    assert sm.on_target(DM, SAMPLES[0]) and not sm.on_live(DM, SAMPLES[0]) and sm.on_live(DM, SAMPLES[-1])


def test_evidence_on_the_map_in_warmup_but_scored_live_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    t0 = 1_000_000.0
    rows = [_s(t0 + 5 + 10 * i, "warmup" if i < 6 else "live", 0 if i < 6 else (i - 6) // 2) for i in range(72)]
    samples = tmp_path / "samples.jsonl"
    samples.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(practice, "SAMPLES", samples)
    monkeypatch.setattr(practice, "INPUTS", tmp_path / "inputs")
    monkeypatch.setattr(practice, "_drill", lambda d: {"id": "dm", "minutes": 10, "score": "dm", "min_shots": 0})
    monkeypatch.setattr(cs2ctl, "cs2_running", lambda: True)
    monkeypatch.setattr(dmdrill, "OUT", tmp_path / "dm")
    ev = practice.evidence(DM | {"started": t0}, now=t0 + 720)
    assert ev["seen_map"] and ev["on_map"] and ev["wins"] == [[t0 + 65, t0 + 720]]
    assert (ev["on_map_min"], ev["kills"], ev["rules"]["raw_10min"]) == (10.9, 32, 29.3)
