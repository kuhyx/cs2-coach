"""coach.history: every session end on record, however it ended."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import history, serverdrills


def _active(tmp: Path, **kw: object) -> Path:
    p = tmp / "active.json"
    p.write_text(json.dumps({"drill": "strafe", "date": "2026-12-15", "started": 1.0, "map": "de_dust2",
                             "server": None, "minutes": 10} | kw))
    return p


def test_no_session_no_line(tmp_path: Path) -> None:
    history.record(tmp_path / "none.json", "dropped", lambda a: {})
    (tmp_path / "bad.json").write_text("{")
    history.record(tmp_path / "bad.json", "dropped", lambda a: {})
    assert history.load() == []


def test_records_why_evidence_and_the_plugin_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(serverdrills, "rows", lambda drill, sid: [{"result": "won", "session": sid}])
    history.record(_active(tmp_path, server="s1"), "logged",
                   lambda a: {"active_min": 9, "verified": True, "secret": 1})
    history.record(_active(tmp_path, drill="dm", map=None, mode="deathmatch"), "dropped", lambda a: {"verified": False})
    a, b = history.load()
    assert (a["why"], a["evidence"], a["rows"], a["map"]) == ("logged", {"active_min": 9, "verified": True},
                                                              [{"result": "won", "session": "s1"}], "de_dust2")
    assert (b["why"], b["rows"], b["map"]) == ("dropped", [], "deathmatch")


def test_score_stage_keeps_its_frozen_evidence(tmp_path: Path) -> None:
    history.record(_active(tmp_path, stage="score", evidence={"score": 3}), "logged", lambda a: 1 / 0)  # type: ignore[arg-type,return-value]
    assert history.load()[0]["evidence"] == {"score": 3}


def test_broken_evidence_or_disk_never_raises(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(a: dict) -> dict:
        raise RuntimeError("x")
    history.record(_active(tmp_path), "stale", boom)
    assert history.load()[0]["evidence"] is None
    monkeypatch.setattr(history, "HISTORY", tmp_path / "file" / "history.jsonl")
    (tmp_path / "file").write_text("not a dir")
    history.record(_active(tmp_path), "stale", lambda a: {})  # logged, not raised


def test_load_skips_bad_lines(tmp_path: Path) -> None:
    p = tmp_path / "h.jsonl"
    p.write_text('{"drill": "a"}\nnot json\n[1]\n{"drill": "b"}\n')
    assert [r["drill"] for r in history.load(p)] == ["a", "b"]
