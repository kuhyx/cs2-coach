"""coach.matchnoshow: ▶ match no-shows tagged and counted per day, and the next ▶ match opens with
the flow, then starts the match itself (review 1797685834: a 1832 s ▶ match, seen_map false, "dropped")."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from coach import dmblock, history, leadin
from coach import matchnoshow as M
from coach import practice as P

DAY = date.today().isoformat()


def match(why: str = "dropped", seen: bool | None = False, day: str = DAY, **kw: object) -> dict:
    ev = None if seen is None else {"seen_map": seen, "elapsed_s": 1832, "on_map_min": 0.0 if not seen else 20.0}
    return {"drill": "match", "date": day, "why": why, "evidence": ev} | kw


def test_kind_from_its_why_or_from_what_the_row_has() -> None:
    assert [M.kind(match(w)) for w in ("no_queue", "long_queue", "left_cs2")] == ["no_queue", "long_queue", "left_cs2"]
    assert M.kind(match()) == "no_queue"  # his 2026-12-19 line: nothing else known
    assert M.kind(match(queue_state="searching")) == M.kind(match(queue_state="queued")) == "long_queue"
    assert M.kind(match(queue_state="idle")) == "no_queue"
    assert M.kind(match(off_focus_s=1373.3)) == "left_cs2"  # out of CS2 most of it
    assert M.kind(match(off_focus_s=100)) == "no_queue"
    assert M.kind(match(seen=True)) is None and M.kind(match("logged", seen=None)) is None
    assert M.kind({"drill": "dm", "why": "no_queue"}) is None


def test_streak_counts_that_days_no_shows_up_to_a_match_on_its_map() -> None:
    other = {"drill": "flow", "date": DAY, "why": "logged", "evidence": {"seen_map": True}}
    h = [match(), match("logged", seen=True), match(), other, match("left_cs2"), match(day="2026-01-01")]
    assert M.streak(h, DAY) == 2  # the flow between them breaks nothing, another day's row is not counted
    assert M.streak(h[:2], DAY) == 0 and M.streak([], DAY) == 0
    assert M.streak([match(day="2026-01-01")], "2026-01-01") == 1


def test_history_tags_a_dropped_match_off_its_map(tmp_path: Path) -> None:
    p = tmp_path / "active.json"
    a = {"drill": "match", "date": DAY, "started": 1.0, "map": None, "mode": None, "server": None, "minutes": 20}
    p.write_text(json.dumps(a | {"off_focus_s": 1500.0}))
    assert history.record(p, "dropped", lambda a: {"seen_map": False, "elapsed_s": 1832})["why"] == "left_cs2"  # type: ignore[index]
    p.write_text(json.dumps(a | {"queue_state": "searching"}))
    assert history.record(p, "dropped", lambda a: {"seen_map": False, "elapsed_s": 900})["why"] == "long_queue"  # type: ignore[index]
    p.write_text(json.dumps(a))
    assert history.record(p, "dropped", lambda a: {"seen_map": False, "elapsed_s": 60})["why"] == "no_queue"  # type: ignore[index]
    assert history.record(p, "dropped", lambda a: {"seen_map": True})["why"] == "dropped"  # type: ignore[index]
    assert history.record(p, "left_cs2", lambda a: {"seen_map": False})["why"] == "left_cs2"  # type: ignore[index]
    assert M.streak(history.load(), DAY) == 1  # the one on its map before the last ends the streak
    assert [r["why"] for r in history.load()] == ["left_cs2", "long_queue", "no_queue", "dropped", "left_cs2"]


@pytest.fixture
def told(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (None, None))  # match: not on the plan
    out: list[tuple[str, str]] = []
    monkeypatch.setattr(dmblock, "_send", lambda head, body: out.append((head, body)))
    return out


def test_after_a_no_show_the_match_opens_with_the_flow_then_the_match(told: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "load", lambda: [match()])
    lead, mins, ahead, then = leadin.pick(P._drill, "match", None, None)
    assert (lead["id"], mins, ahead, then) == ("flow", M.FLOW_MIN, None, ["match", None, 20 - M.FLOW_MIN])
    assert lead["launch"].get("server") and told == []  # the flow loads straight onto a map
    assert leadin.pick(P._drill, *then) == (P.MATCH, 17, None, None)  # then the match itself, no flow again
    assert told == [(M.HEAD, M.BODY.format(n=1))]  # and he hears to queue it now


def test_a_bare_match_otherwise(told: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "load", lambda: [match(), match("logged", seen=True)])
    assert leadin.pick(P._drill, "match", None, None) == (P.MATCH, None, None, None)
    assert leadin.pick(P._drill, "match", None, 17) == (P.MATCH, 17, None, None)
    monkeypatch.setattr(history, "load", lambda: [match(day="2026-01-01")])  # another day's no-show
    assert leadin.pick(P._drill, "match", None, None)[0] == P.MATCH
    assert told == []


def test_the_flow_never_outlasts_the_match(told: list, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(history, "load", lambda: [match()])
    monkeypatch.setattr(leadin.today, "slot", lambda d, day: (M.FLOW_MIN, None))
    assert leadin.pick(P._drill, "match", None, None) == (P.MATCH, M.FLOW_MIN, None, None)


def test_ingest_imports_on_its_own() -> None:
    """coach.ingest died at import (2026-12-19 15:34): dmblock -> dmmaps -> history -> matchnoshow -> dmblock."""
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    subprocess.run([sys.executable, "-c", "import coach.ingest"], check=True)
