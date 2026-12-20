"""coach.claudegate: the coach's Claude calls pause near his weekly usage limit (no real systemd, claude or board)."""
from __future__ import annotations

import contextlib
import json
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import claudegate as C
from coach import drillchat, gui_data, ideas, reviewplan, roundreview, sessionreview as S

NOW = 1_797_778_700.0
SESSION_QUEUE, ROUND_QUEUE = S.queue, roundreview.queue  # the real ones: conftest stubs them per test


def probe(use: float, at: float = NOW - 60, resets: float = NOW + 86400) -> None:
    C.PROBE.write_text(json.dumps({"at": at, "seven_day": {"utilization": use, "resets_at": resets}}))


def test_paused_by_his_pause_or_the_usage_reading() -> None:
    assert C.paused(NOW) is None  # no file, no reading
    probe(0.5)
    assert C.paused(NOW) is None
    probe(0.96)
    assert "96%" in (C.paused(NOW) or "")
    probe(0.96, at=NOW - C.STALE_S - 1)  # an old reading says nothing
    assert C.paused(NOW) is None
    probe(0.96, resets=NOW - 1)  # the week reset since
    assert C.paused(NOW) is None
    assert C.pause(now=NOW) == NOW + C.WEEK_S  # the reset already past: a week
    C.pause(NOW + 100, now=NOW)
    assert "paused by kuhy" in (C.paused(NOW) or "")
    assert C.paused(NOW + 101) is None
    C.PAUSE.write_text("junk")
    assert C.paused(NOW) is None


def test_pause_defaults_to_the_weeks_reset() -> None:
    probe(0.5, resets=NOW + 500)
    assert C.pause(now=NOW) == NOW + 500
    assert json.loads(C.PAUSE.read_text())["until"] == NOW + 500


def test_session_and_round_reviews_held_then_resumed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S, "REVIEWS", tmp_path / "reviews")
    t = {"reviews": [{"id": "r1", "feedback": {"status": "pending"}}, {"id": "r2", "feedback": {"status": "done"}}]}
    monkeypatch.setattr(roundreview, "_tracker", lambda: t)
    monkeypatch.setattr(gui_data, "save_tracker", lambda x: None)
    monkeypatch.setattr(roundreview, "locked", contextlib.nullcontext)
    rec = {"drill": "spray", "date": "2026-12-20", "started": time.time() - 600, "ended": time.time()}
    C.pause(time.time() + 3600)
    with mock.patch("subprocess.run") as run:
        assert SESSION_QUEUE(rec) and ROUND_QUEUE("r1")
        run.assert_not_called()  # nothing started while paused
    d = json.loads(next((tmp_path / "reviews").glob("*.json")).read_text())
    assert d["status"] == "pending" and "paused by kuhy" in d["paused"]
    assert t["reviews"][0]["feedback"]["status"] == "pending" and t["reviews"][0]["feedback"]["paused"]
    assert C.held() == ([d["id"]], ["r1"])
    with mock.patch.object(C.subprocess, "run") as run:
        assert C.resume().startswith("still paused")
        run.assert_not_called()
        C.PAUSE.unlink()
        run.return_value.returncode = 0
        assert C.resume() == "resumed 2 of 2 held reviews"
    units = [c.args[0][2] for c in run.call_args_list]
    assert units == [f"--unit=cs2-coach-review-{d['id']}", "--unit=cs2-coach-roundreview-r1"]


def test_no_claude_while_paused(monkeypatch: pytest.MonkeyPatch) -> None:
    C.pause(time.time() + 3600)
    with mock.patch.object(drillchat.subprocess, "run") as run:
        assert drillchat.ask("hi") is None  # his chat line gets the fallback
        run.assert_not_called()
    monkeypatch.setattr(ideas, "token", lambda: pytest.fail("no board call while paused"))
    assert ideas.ensure() == "paused"
    monkeypatch.setattr(reviewplan, "due", lambda now: ([{"id": "1"}], ""))
    assert reviewplan.kick(time.time()).startswith("no plan: paused by kuhy")
    assert reviewplan.run(time.time()) is None


def test_round_review_run_holds_while_paused(monkeypatch: pytest.MonkeyPatch) -> None:
    t = {"reviews": [{"id": "r1", "feedback": {"status": "pending"}}]}
    monkeypatch.setattr(roundreview, "_tracker", lambda: t)
    monkeypatch.setattr(gui_data, "save_tracker", lambda x: None)
    monkeypatch.setattr(roundreview, "locked", contextlib.nullcontext)
    monkeypatch.setattr(S, "ask", lambda text: pytest.fail("no Claude while paused"))
    C.pause(time.time() + 3600)
    fb = roundreview.run("r1")
    assert fb is not None and fb["status"] == "pending" and fb["paused"].startswith("paused by kuhy")


def test_main(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    assert C.main([]) == 0 and capsys.readouterr().out == "not paused\n"
    assert C.main(["pause", str(time.time() + 3600)]) == 0 and "paused until" in capsys.readouterr().out
    assert C.main([]) == 0 and capsys.readouterr().out.startswith("paused by kuhy")
    assert C.main(["resume"]) == 0 and capsys.readouterr().out.startswith("still paused")
    assert C.main(["unpause"]) == 0 and capsys.readouterr().out == "not paused\n"
    monkeypatch.setattr(C.sys, "argv", ["x"])
    probe(0.5)
    with mock.patch.object(C, "held", return_value=([], [])):
        assert C.main(["resume"]) == 0 and capsys.readouterr().out == "nothing held\n"
        assert C.main() == 0
