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


def test_played_sums_the_minutes_sessions_paid_per_plan_day(tmp_path: Path) -> None:
    p = tmp_path / "h.jsonl"
    ok = {"countable": True, "active_min": 44}
    rows = [{"drill": "dm", "date": "2026-12-17", "for": "2026-12-20", "why": "partial", "evidence": ok},
            {"drill": "dm", "date": "2026-12-18", "for": "2026-12-20", "why": "dropped", "evidence": ok | {"active_min": 3}},
            {"drill": "a", "date": "2026-12-18", "why": "stale", "evidence": ok | {"active_min": 7}},  # for its own day
            {"drill": "a", "date": "2026-12-18", "why": "logged", "evidence": ok},  # logged: the drill done, paid too
            {"drill": "a", "date": "2026-12-18", "why": "crashed", "evidence": ok},  # paid the lock: counts too
            {"drill": "a", "date": "2026-12-18", "why": "dropped", "evidence": {"active_min": 9}},  # not credited
            {"drill": "a", "date": "2026-12-18", "why": "dropped", "evidence": None},
            # from before "countable" (kuhy's 5' of peeks on Dec 17 read 0): verified, credited
            {"drill": "p", "date": "2026-12-17", "why": "logged", "evidence": {"verified": True, "active_min": 5}},
            {"drill": "p", "date": "2026-12-17", "why": "dropped", "evidence": {"verified": False, "active_min": 2}},
            # logged: its active minutes, as the lock counts them (not its 47' in full: one count everywhere)
            {"drill": "n", "date": "2026-12-18", "why": "logged", "minutes": 47, "evidence": ok | {"active_min": 38}},
            {"drill": "n", "date": "2026-12-18", "why": "dropped", "minutes": 50, "evidence": ok | {"active_min": 3}},
            # a lead-in (flow before strafe): its minutes are the drill's it leads into
            {"drill": "flow", "lead_of": "s", "date": "2026-12-18", "why": "logged", "evidence": ok | {"active_min": 5}},
            {"drill": "s", "date": "2026-12-18", "why": "logged", "evidence": ok | {"active_min": 10}}]
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert history.played(p) == {"2026-12-20": {"dm": 47}, "2026-12-18": {"a": 95, "n": 41, "s": 15}, "2026-12-17": {"p": 5}}


def test_records_the_plan_day(tmp_path: Path) -> None:
    history.record(_active(tmp_path, **{"for": "2026-12-20"}), "partial", lambda a: {"active_min": 4, "countable": True})
    assert history.load()[-1]["for"] == "2026-12-20"


def test_a_lead_in_records_the_drill_it_leads_into(tmp_path: Path) -> None:
    row = history.record(_active(tmp_path, then=["strafe", None, 10]), "logged", lambda a: {"active_min": 5})
    assert row is not None and row["lead_of"] == "strafe"
