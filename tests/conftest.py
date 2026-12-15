"""Every test: the drill server's marker lives in a temp dir, so no test can stop kuhy's live
server. test_practice's abort ran the real peekserver.stop(): the marker existed while a drill
ran, so each commit and push (the hooks run the suite) killed it ("app id invalid" on join).
Nor can one write to his session history (coach.history.HISTORY) or his reports (coach.review)."""
from __future__ import annotations

from pathlib import Path

import pytest

from coach import dmdrill, history, peekserver, recording, review, sessionreview


@pytest.fixture(autouse=True)
def _no_live_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(peekserver, "MARK", tmp_path / "peekserver.json")
    monkeypatch.setattr(history, "HISTORY", tmp_path / "history.jsonl")
    monkeypatch.setattr(review, "REPORTS", tmp_path / "reports")
    # never move the drill server's demos (tests/test_recording.py lifts it)
    monkeypatch.setattr(recording, "_csgo", lambda: None)
    monkeypatch.setattr(dmdrill, "_logs_dir", lambda: None)  # his CS2's local game logs
    # no real review job (systemd-run, claude), no writes to his reviews and choices
    monkeypatch.setattr(sessionreview, "queue", lambda rec: False)
    for k in ("REVIEWS", "DECISIONS", "QUEUE"):
        monkeypatch.setattr(sessionreview, k, tmp_path / "reviews" / k.lower())
    monkeypatch.setattr(recording, "DRILL_DEMOS", tmp_path / "drill_demos")
