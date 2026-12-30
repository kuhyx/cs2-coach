"""coach.reviewplan: the week's plan across his round reviews, on its own once every flag is reviewed (no real
claude, systemd or board; a temp tracker, matches, plans and reports)."""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import date
from pathlib import Path
from unittest import mock

import pytest

from coach import gui_data as G, ideas, plan as P, reviewplan as RP, roundreview as R, sessionreview as S

REAL_QUEUE = RP.queue  # conftest fences it in every test
WED = time.mktime(date(2026, 12, 16).timetuple()) + 12 * 3600  # played on Wednesday
SAT = WED + 3 * 86400  # the plan: Saturday, same week
NEXT = WED + 7 * 86400  # Wednesday of the next week
FLAGS = [{"tick": 100, "round": 3, "kind": "utility", "place": "A", "why": "held a flash"},
         {"tick": 200, "round": 7, "kind": "moving", "place": "B", "why": "moved"}]
MATCH = {"map": "de_mirage", "leak": {"kind": "utility", "count": 2, "of": 9, "cue": "x"}, "kd": 1.1, "adr": 80,
         "flagged_rounds": FLAGS}
ANSWER = {"report": "# This plan reads his 2 reviews\n", "drill_changes": [
    {"drill": "review", "title": "Shorter guide", "why": "Plan reports/review-plan-2026-12-19.md", "change": "c"}, "x"]}


def review(i: str, tick: int, rnd: int, status: str = "done", **kw: object) -> dict:
    return {"id": i, "date": "2026-12-16", "match": "m1", "tick": tick, "round": rnd, "note": "n", "seconds": 80,
            "feedback": {"status": status, "read": "r", "lessons": ["l"], "drill_changes": [{"id": f"{i}-0"}]}} | kw


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    R.MATCHES.mkdir()
    (R.MATCHES / "m1.json").write_text(json.dumps(MATCH))
    monkeypatch.setattr(RP, "DEMOS", tmp_path / "demos")
    (tmp_path / "demos").mkdir()
    (tmp_path / "demos" / "m1.dem").write_text("")
    os.utime(tmp_path / "demos" / "m1.dem", (WED, WED))
    monkeypatch.setattr(ideas, "ensure", lambda: "told")
    monkeypatch.setattr(R.roundguide, "guide", lambda rep, f: None)
    return tmp_path


def tracker(*reviews: dict) -> None:
    G.save_tracker({"reviews": list(reviews)})


def test_state_round_trip_and_a_bad_file(env: Path) -> None:
    assert RP.state() == {}
    RP._save({"status": "done"})
    assert RP.state() == {"status": "done"}
    RP._path().write_text("[]")
    assert RP.state() == {}


def test_last_falls_back_to_the_hand_plans() -> None:
    assert RP.last({}) == (0, None)
    P.PLANS.mkdir(parents=True)
    (P.PLANS / "1797713043657.json").write_text(json.dumps({"id": "1797713043657", "source": "reports/review-plan-x.md"}))
    (P.PLANS / "9.json").write_text(json.dumps({"id": "9999999999999", "source": "reports/other.md"}))
    assert RP.last({}) == (1797713043657, 1797713043.657)
    assert RP.last({"made": 5.0, "read": "12"}) == (12, 5.0)


def test_matches_played_by_the_demo_else_the_report(env: Path) -> None:
    (R.MATCHES / "m2.json").write_text(json.dumps({"map": "de_dust2"}))
    (R.MATCHES / "bad.json").write_text("not json")
    (R.MATCHES / "list.json").write_text("[]")
    ms = RP.matches()
    assert sorted(ms) == ["m1", "m2"] and ms["m1"]["_played"] == WED
    assert ms["m2"]["_played"] == (R.MATCHES / "m2.json").stat().st_mtime


def test_no_matches_folder(tmp_path: Path) -> None:
    assert RP.matches() == {}


def test_week_of_a_review(env: Path) -> None:
    ms = RP.matches()
    assert RP.week_of(review("1", 100, 3), ms) == date(2026, 12, 14)
    assert RP.week_of(review("1", 100, 3, match="gone", date="2026-12-22"), ms) == date(2026, 12, 21)
    assert RP.week_of(review("1", 100, 3, match="gone", date=None), ms) is None


def test_due_waits_for_every_flag_of_the_week(env: Path) -> None:
    assert RP.due(SAT) == ([], "no new round review")
    tracker(review("10", 100, 3), review("11", 0, 7, status="failed"), {"id": "x"})
    new, why = RP.due(SAT)
    assert new == [] and why == "1 flagged rounds not reviewed yet: m1 r7"
    tracker(review("10", 100, 3), review("11", 0, 7))  # round 7 by its round: the tick moved
    new, why = RP.due(SAT)
    assert [r["id"] for r in new] == ["10", "11"] and why == ""


def test_due_skips_other_weeks_matches(env: Path) -> None:
    (R.MATCHES / "m0.json").write_text(json.dumps({"flagged_rounds": FLAGS}))
    os.utime(R.MATCHES / "m0.json", (WED - 7 * 86400,) * 2)  # last week's, unreviewed: not this plan's
    tracker(review("10", 100, 3), review("11", 200, 7))
    assert [r["id"] for r in RP.due(SAT)[0]] == ["10", "11"]


def test_due_says_no_while_running_failed_or_made_this_week(env: Path) -> None:
    tracker(review("10", 100, 3), review("11", 200, 7))
    RP._save({"status": "running", "tried": SAT - 60})
    assert RP.due(SAT) == ([], "a plan is being written")
    assert RP.due(SAT + RP.RUN_S)[1] == ""  # a dead run
    RP._save({"status": "failed", "tried": SAT - 60})
    assert RP.due(SAT) == ([], "the last read failed; tried again later")
    RP._save({"status": "done", "made": SAT - 60, "read": 9})
    assert RP.due(SAT) == ([], "a plan was made this week")
    RP._save({"status": "done", "made": SAT - 7 * 86400, "read": 10})
    assert [r["id"] for r in RP.due(SAT)[0]] == ["11"]
    RP._save({"status": "done", "made": SAT - 7 * 86400, "read": 11})
    assert RP.due(NEXT) == ([], "no new round review")


def test_brief_holds_the_week_the_matches_and_each_read(env: Path) -> None:
    (env / "reports").mkdir()
    (env / "reports" / "review-plan-2026-12-19.md").write_text("x")
    new = [review("10", 100, 3), review("11", 200, 7, feedback={"status": "done"})]
    b = RP.brief(new, RP.matches())
    assert b["week"]["reviews"] == 2 and b["week"]["review_s"] == 160 and b["week"]["review_h"] is not None
    m = b["matches"]["m1"]
    assert m["played"] == "2026-12-16" and m["leak"] == {"kind": "utility", "count": 2, "of": 9}
    assert m["stats"]["kd"] == 1.1 and m["flags"][1] == {"round": 7, "kind": "moving", "place": "B", "why": "moved"}
    r = b["reviews"][0]
    assert r["id"] == "10" and r["flag"]["kind"] == "utility" and "earlier" not in r
    assert r["coach"]["read"] == "r" and r["drill_changes"] == ["10-0"] and b["reviews"][1]["drill_changes"] == []
    assert b["earlier_plans"] == ["reports/review-plan-2026-12-19.md"]
    assert "THE WEEK" in RP.prompt(b) and RP.SHAPE in RP.prompt(b)
    assert "never by how fast he threw" in RP.prompt(b)  # coach.throwrule, kuhy 2026-12-20
    with mock.patch.object(G, "plan", side_effect=KeyError("start_date")):
        assert RP.brief(new, {})["week"]["review_h"] is None


def test_run_writes_the_plan_and_queues_its_items(env: Path) -> None:
    tracker(review("10", 100, 3), review("11", 200, 7))
    with mock.patch.object(S, "ask", return_value=ANSWER) as ask:
        out = RP.run(SAT)
    assert "THE WEEK" in ask.call_args[0][0]
    day = date.fromtimestamp(SAT).isoformat()
    md = env / "reports" / f"review-plan-{day}.md"
    assert md.read_text() == ANSWER["report"].strip() + "\n"
    raw = json.loads((env / "reports" / f"review-plan-{day}.ideas.json").read_text())
    assert raw == {"source": f"reports/review-plan-{day}.md", "drill_changes": [ANSWER["drill_changes"][0]]}
    assert out["status"] == "done" and out["read"] == 11 and out["board"] == "told"
    assert out["ideas"] == [f"{out['plan']}-0"] and P.load()[0]["source"] == raw["source"]
    assert RP.state() == out
    assert RP.run(SAT + 60) is None  # made this week


def test_run_a_second_plan_of_the_day_and_one_with_no_item(env: Path) -> None:
    tracker(review("10", 100, 3), review("11", 200, 7))
    day = date.fromtimestamp(SAT).isoformat()
    (env / "reports").mkdir()
    (env / "reports" / f"review-plan-{day}.md").write_text("hand")
    (env / "reports" / f"review-plan-{day}-2.md").write_text("hand")
    with mock.patch.object(S, "ask", return_value={"report": "r"}):
        out = RP.run(SAT)
    assert out["report"] == f"reports/review-plan-{day}-3.md" and out["plan"] is None and out["ideas"] == []
    assert P.load() == []


def test_run_failed_read(env: Path) -> None:
    tracker(review("10", 100, 3), review("11", 200, 7))
    with mock.patch.object(S, "ask", return_value=None):
        assert RP.run(SAT) == {"status": "failed"}
    assert RP.state() == {"status": "failed", "tried": SAT, "error": "no report in the answer"}
    assert [c["drill"] for c in P.changes()] == ["review"]  # the failure is an idea: todoImplementer fixes it
    with mock.patch.object(S, "ask", return_value={"report": " "}):
        assert RP.run(SAT + RP.RETRY_S) == {"status": "failed"}
    assert [c["title"] for c in P.changes()] == [f"Failed: Week plan {RP._monday(SAT)}"]  # the retry: the same idea


def test_queue_starts_a_unit() -> None:
    with mock.patch.object(RP.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
        assert REAL_QUEUE()
    cmd = run.call_args[0][0]
    assert cmd[:3] == ["systemd-run", "--user", "--unit=cs2-coach-reviewplan"]
    assert cmd[-2:] == ["coach.reviewplan", "run"]
    with mock.patch.object(RP.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)):
        assert not REAL_QUEUE()


def test_kick_and_main(env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    assert RP.kick(SAT) == "no plan: no new round review"
    tracker(review("10", 100, 3), review("11", 200, 7))
    assert RP.kick(SAT) == "plan not started: one runs already"
    monkeypatch.setattr(RP, "queue", lambda: True)
    assert RP.kick(SAT) == "plan started on 2 reviews"
    monkeypatch.setattr(RP.time, "time", lambda: SAT)
    assert RP.main([]) == 0 and "plan started" in capsys.readouterr().out
    with mock.patch.object(S, "ask", return_value=None):
        assert RP.main(["run"]) == 1
    assert RP.main(["run"]) == 0 and "failed" in capsys.readouterr().out  # tried again later
    with mock.patch.object(RP.sys, "argv", ["x"]):
        assert RP.main() == 0
