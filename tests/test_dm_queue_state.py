"""Review 1797520982-5: each DM start off the map keeps how the coach's queue stood as he left
(coach.dmqueue.state), so the review tells a failed queue from his quit (coach.dmretry,
coach.review)."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from coach import dmqueue, dmretry, history, review

DAY = "2026-12-17"


def _end(tmp: Path, ev: dict | None, started: object = 1000.0, why: str = "dropped", drill: str = "dm") -> dict | None:
    p = tmp / "active.json"
    p.write_text(json.dumps({"drill": drill, "date": DAY, "started": started, "mode": "deathmatch", "minutes": 10}))
    return history.record(p, why, lambda a: ev)  # type: ignore[arg-type,return-value]


def _queue(state: str, started: float = 1000.0) -> None:
    dmqueue.STATE.write_text(json.dumps({"state": state, "started": started, "t": started + 5}))


def test_retries_keep_their_queue_states_and_ride_on_the_next_line(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, "coach.history")
    _queue("trying")
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 26}) is None
    _queue("queued")
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 75}) is None
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 31}) is None
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 64}, started=None) is None  # no start time: none
    assert "queue trying" in caplog.text and "queue queued" in caplog.text
    row = _end(tmp_path, {"seen_map": True, "elapsed_s": 900, "verified": True}, why="logged")
    assert row is not None and row["queue_retry_states"] == {"trying": 1, "queued": 2, "none": 1}
    assert "queue_state" not in row  # on the map: no queue state of its own


def test_a_no_queue_line_says_its_queue_state(tmp_path: Path) -> None:
    _queue("timeout")
    row = _end(tmp_path, {"seen_map": False, "elapsed_s": 200})
    assert row is not None and (row["why"], row["queue_state"]) == ("no_queue", "timeout")
    _queue("queued", started=1.0)  # another start's queue: none for this one
    assert _end(tmp_path, {"seen_map": False, "elapsed_s": 200})["queue_state"] == "none"  # type: ignore[index]
    assert "queue_state" not in _end(tmp_path, {"seen_map": False, "elapsed_s": 200}, drill="strafe")  # type: ignore[operator]


def test_an_old_retries_file_without_states_still_counts(tmp_path: Path) -> None:
    history.HISTORY.with_name(dmretry.RETRIES).write_text(json.dumps({"date": DAY, "n": 2, "s": 50, "q": [1]}))
    _end(tmp_path, {"seen_map": False, "elapsed_s": 10})
    row = _end(tmp_path, {"seen_map": True, "elapsed_s": 900}, why="logged")
    assert row is not None and (row["queue_retries"], row["queue_retry_states"]) == (3, {"none": 1})


def test_review_says_whether_the_queue_failed_or_he_quit() -> None:
    h: list[dict] = [{"drill": "dm", "why": "logged", "queue_retries": 3, "queue_retry_states": {"queued": 2, "trying": 1},
          "evidence": {"verified": True}},
         {"drill": "dm", "why": "no_queue", "queue_state": "queued", "evidence": {"seen_map": False}},
         {"drill": "dm", "why": "no_queue", "queue_state": "odd", "evidence": {"seen_map": False}}]
    facts, _ = review.drill({"id": "dm", "name": "DM"}, h, [])
    assert ("DM starts left in the menu, by the coach's queue: 3 searching (he left), "
            "1 still clicking (queue never got through), 1 odd") in facts
    facts, _ = review.drill({"id": "dm", "name": "DM"}, [h[0] | {"queue_retry_states": None}], [])
    assert not any("by the coach's queue" in f for f in facts)
