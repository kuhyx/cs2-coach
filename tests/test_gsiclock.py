"""A GSI post is timed when it arrives, not when the coach is free (coach.gsiclock)."""
from __future__ import annotations

import json
import threading
import time
from collections import deque

import pytest

from coach import automatch, gsiclock, history
from coach import practice as P


def post(phase: str = "live", stamp: int | None = 7) -> dict:
    return {"provider": {"steamid": "1", "timestamp": stamp},
            "map": {"name": "de_dust2", "mode": "deathmatch", "phase": phase},
            "player": {"steamid": "1", "activity": "playing"}}


@pytest.fixture
def session(tmp_path, monkeypatch):
    for name, value in (("DATA", tmp_path), ("ACTIVE", tmp_path / "active.json"), ("SAMPLES", tmp_path / "s.jsonl")):
        monkeypatch.setattr(P, name, value)
    monkeypatch.setattr(P.dmqueue, "note", lambda s: None)
    monkeypatch.setattr(automatch, "arrival", lambda s: None)
    monkeypatch.setattr(automatch, "LAST_GSI", [None])
    monkeypatch.setattr(gsiclock, "_PENDING", deque())
    a = {"drill": "dm", "started": time.time() - 60, "mode": "deathmatch"}
    P._save_active(a)
    return a


def rows() -> list[dict]:
    return [json.loads(x) for x in P.SAMPLES.read_text().splitlines()]


def test_posts_that_wait_for_the_lock_keep_their_arrival_time_and_order(session):
    threads = [threading.Thread(target=P.on_gsi, args=(post(p),)) for p in ("warmup", "live")]
    with P.LOCK:
        sent = time.time()
        for i, t in enumerate(threads):
            t.start()
            while len(gsiclock._PENDING) <= i:
                time.sleep(0.001)
        arrived = time.time()
        time.sleep(1.0)
    for t in threads:
        t.join(5)
    got = rows()
    assert [s["phase"] for s in got] == ["warmup", "live"]
    assert all(sent <= s["t"] <= arrived and s["wait"] >= 1.0 and s["game_t"] == 7 for s in got)
    assert automatch.LAST_GSI[0]["phase"] == "live"
    assert gsiclock.evidence(got) == {"gsi_wait_s": max(s["wait"] for s in got)}


def test_a_post_from_before_the_session_is_not_its_sample(session):
    session["started"] = time.time() + 60
    P._save_active(session)
    P.on_gsi(post())
    assert not P.SAMPLES.exists()
    assert automatch.LAST_GSI[0]["phase"] == "live"  # still the newest post


def test_a_post_without_a_provider_has_no_game_time(session):
    body = post()
    del body["provider"]
    P.on_gsi(body)
    assert rows()[0]["game_t"] is None


def test_old_samples_give_no_key_and_the_history_row_keeps_it():
    assert gsiclock.evidence([{"t": 1.0}]) == {}
    assert gsiclock.evidence([{"t": 1.0}, {"t": 2.0, "wait": 0.4}]) == {"gsi_wait_s": 0.4}
    assert "gsi_wait_s" in history.KEEP
