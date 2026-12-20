"""The app's side of coach.changes: the state's "changes", the change_rating action, /api/change/<sha>, and his
rejections in every review's prompt."""
from __future__ import annotations

import json

import pytest

from coach import changes, gui_app, gui_data, reviewinput


def test_state_has_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(changes, "state", lambda: {"peeks": {"since": "x", "items": []}})
    assert gui_data.state()["changes"] == {"peeks": {"since": "x", "items": []}}


def test_change_rating_action(monkeypatch: pytest.MonkeyPatch) -> None:
    got = []

    def rate(*a: str) -> None:
        if a[1] == "meh":
            raise ValueError("rating: one of neutral, up, down")
        got.append(a)
    monkeypatch.setattr(changes, "rate", rate)
    gui_data.apply("change_rating", {"sha": "s", "rating": "down", "note": "bad"})
    assert got == [("s", "down", "bad")]
    with pytest.raises(gui_data.BadRequest):
        gui_data.apply("change_rating", {"sha": "s", "rating": "meh"})


def test_change_body_route(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(changes, "body", lambda sha: "msg" if sha == "a1" else None)
    code, body, _, _ = gui_app.route("/api/change/a1")
    assert code == 200 and json.loads(body) == {"body": "msg"}
    assert gui_app.route("/api/change/zz")[0] == 404


def test_rejected_in_the_earlier_ideas(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    monkeypatch.setattr(changes, "rejected", lambda: "\n\nREJECTED")
    assert reviewinput.earlier([], "peeks", tmp_path) == "\n\nREJECTED"
    big = [{"id": f"1-{n}", "drill": "spray", "title": "x" * 300} for n in range(80)]
    assert reviewinput.earlier(big, "peeks", tmp_path).endswith("\n\nREJECTED")
