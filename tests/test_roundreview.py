"""coach.roundreview: Claude's read of a round he reviewed (no real claude or systemd, a temp tracker)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import claudegate
from coach import gui_data as G, ideas, roundreview as R, sessionreview as S

FLAG = {"tick": 17283, "round": 3, "place": "Underpass", "killer_weapon": "ak47", "kind": "utility", "leak": True,
        "why": "died holding 1 grenade you never threw: flashbang", "death_tick": 17603,
        "also": ["you fired first, 0.14 s before him"], "mate_dist": 370, "mate_saw": None, "seen_by": 1,
        "held": ["flashbang"], "eco": {"kind": "eco"}}
REPORT = {"map": "de_mirage", "leak": {"kind": "utility", "drill": "flashes"}, "verdict": "v",
          "flagged_rounds": [FLAG, {"tick": 99, "round": 7}]}
GUIDE = {"facts": {"aim_off": 0.7}, "questions": [
    {"q": "Who shot first?", "options": ["You", "Him"], "answer": 0, "why": "0.14 s apart", "hint": "h"},
    {"q": "Which one could have won?", "options": ["A flash", "None"], "answer": None, "why": "", "hint": ""}]}
ANSWERS = [{"q": "Who shot first?", "pick": "Him", "demo": "You"}, {"q": "Crosshair?", "pick": "On him", "demo": "On him"},
           {"q": "Which one could have won?", "pick": "A flash", "demo": None}, {"q": "Still?", "pick": "Not sure",
                                                                                 "demo": "Still"},
           {"q": "Grenades?", "pick": None, "demo": "One"}]
ANSWER = {"feedback": "Good plan.", "read": "Your aim was fine: 1° off.", "plan": "Flash first: yes.",
          "corrections": ["crosshair was on him", ""], "lessons": ["flash before the peek"], "extra": 1,
          "drill_changes": [{"drill": "flashes", "title": "pop flash before a peek", "why": "w", "change": "c"}, "x"]}


@pytest.fixture
def env(tmp_path: Path) -> Path:
    (tmp_path / "matches").mkdir()
    (tmp_path / "matches" / "m1.json").write_text(json.dumps(REPORT))
    return tmp_path


def review(**kw: object) -> dict:
    return {"date": "2026-12-19", "match": "m1", "tick": 17283, "round": 3, "note": "crosshair higher", "seconds": 117,
            "id": "5", "answers": ANSWERS, "feedback": {"status": "pending"}} | kw


def claude(answer: object, rc: int = 0) -> subprocess.CompletedProcess:
    out = json.dumps({"result": "Here: " + json.dumps(answer) + " done"})
    return subprocess.CompletedProcess([], rc, out, "")


def test_answers_and_stamp() -> None:
    sent = ANSWERS + [{"q": " "}, "x", {"q": "Long?", "pick": "p" * 300, "demo": ""}]
    got = R.answers(sent)
    assert got[:5] == ANSWERS and got[5] == {"q": "Long?", "pick": "p" * 200, "demo": None}
    assert R.answers(None) == [] and R.answers({"q": "x"}) == [] and len(R.answers([{"q": "q"}] * 30)) == 20
    with mock.patch.object(R.time, "time", return_value=1000.0):
        assert R.stamp([]) == "1000000"
        assert R.stamp([{"id": "2000000"}, {"id": "x"}, {}]) == "2000001"  # above every earlier one


def test_flag_of_verdict_brief(env: Path) -> None:
    assert R.flag_of({"match": "none"}) == (None, None)
    assert R.flag_of(review())[1] is FLAG or R.flag_of(review())[1] == FLAG
    assert R.flag_of(review(tick=1, round=7))[1] == {"tick": 99, "round": 7}  # re-analysed: by round
    assert R.flag_of(review(tick=1, round=0))[1] is None
    assert [R.verdict(a) for a in ANSWERS] == ["wrong", "right", "his own judgement: no demo answer", "not sure",
                                               "not answered"]
    with mock.patch.object(R.roundguide, "guide", return_value=GUIDE) as guide:
        b = R.brief(review(), [review(id="1", note="n" * 500, feedback={"lessons": ["l"]})])
    assert guide.call_args[0][1] == FLAG
    assert b["flag"]["mate_saw"] is None and b["flag"]["held"] == ["flashbang"] and "death_tick" not in b["flag"]
    assert b["guide"]["questions"][0]["demo"] == "You" and b["guide"]["questions"][1]["demo"] is None
    assert b["answers"][0]["verdict"] == "wrong" and b["answers_note"] is None
    assert b["match"] == {"map": "de_mirage", "leak": REPORT["leak"], "verdict": "v"}
    assert b["earlier"] == [{"date": "2026-12-19", "round": 3, "note": "n" * 400, "lessons": ["l"], "kind": "utility",
                             "read": ""}]
    old = R.brief(review(match="none", answers=None), [])  # an older review: no answers, no report
    assert (old["answers"], old["flag"], old["guide"], old["match"]) == (None, None, None, None)
    assert "not saved" in old["answers_note"]
    p = R.prompt(b)
    assert "Distance alone does not mean a trade" in p and "mate_saw" in p and p.endswith(json.dumps(b))
    assert "never by how fast he threw" in p  # coach.throwrule, kuhy 2026-12-20


def test_run_writes_the_feedback(env: Path) -> None:
    G.save_tracker({"reviews": [review(id="4", feedback={"status": "done", "drill_changes": [
        {"drill": "flashes", "title": "older idea", "id": "4-0"}]}), review()]})
    assert R.run("nope") is None
    with mock.patch.object(S.subprocess, "run", return_value=claude(ANSWER)) as run:
        fb = R.run("5")
    text = run.call_args[1]["input"]
    assert "ROUND REVIEW" in text and "EARLIER IDEAS" in text and '"4-0"' in text  # the earlier drill ideas
    assert fb["status"] == "done" and fb["feedback"] == "Good plan." and fb["corrections"] == ["crosshair was on him"]
    assert fb["lessons"] == ["flash before the peek"] and "extra" not in fb
    assert fb["drill_changes"] == [{"drill": "flashes", "title": "pop flash before a peek", "why": "w", "change": "c",
                                    "id": "5-0"}]
    assert G.load_tracker()["reviews"][1]["feedback"] == fb
    # the ideas see it: accepted with the session reviews' ones
    assert [c["id"] for c in ideas.left(S.load(), {})] == ["4-0", "5-0"]
    assert [c["id"] for c in R.roundideas.changes(skip="5")] == ["4-0"]
    with mock.patch.object(S, "ask", return_value=None):
        assert R.run("5")["status"] == "failed"

    def gone(text: str) -> dict:  # he deleted it meanwhile: nothing written
        G.save_tracker({"reviews": []})
        return ANSWER
    with mock.patch.object(S, "ask", side_effect=gone):
        G.save_tracker({"reviews": [review()]})
        assert R.run("5")["status"] == "done"
    assert G.load_tracker()["reviews"] == []


def test_context_for_session_reviews(env: Path) -> None:
    assert R.context() == ""
    G.save_tracker({"reviews": [review(id=str(n), note=f"note {n}") for n in range(15)]})
    c = R.context()
    assert c.startswith("\n\nHIS ROUND REVIEWS") and "note 14" in c and "note 2" not in c and "note 3" in c
    with mock.patch.object(S, "ask", return_value=None) as ask:
        S.review({"drill": "spray", "date": "2026-12-15", "started": 1.0, "ended": 700.0, "rows": []})
    assert "HIS ROUND REVIEWS" in ask.call_args[0][0]  # a session review weighs them in its drills


def test_queue_starts_a_unit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()  # conftest's fence on queue
    monkeypatch.setattr(claudegate, "PAUSE", tmp_path / "pause.json")  # not his pause nor his live usage, again
    monkeypatch.setattr(claudegate, "PROBE", tmp_path / "probe.json")
    with mock.patch.object(R.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
        assert R.queue("5")
    cmd = run.call_args[0][0]
    assert cmd[:3] == ["systemd-run", "--user", "--unit=cs2-coach-roundreview-5"] and cmd[-2:] == ["coach.roundreview", "5"]
    with mock.patch.object(R.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)):
        assert not R.queue("5")


def test_main_one_and_the_backfill(env: Path) -> None:
    old = {k: v for k, v in review().items() if k not in ("id", "answers", "feedback")}
    G.save_tracker({"reviews": [old, dict(old, round=7, tick=99), review(id="5000", feedback={"status": "done"})]})
    with mock.patch.object(R.time, "time", return_value=1.0), \
            mock.patch.object(S, "ask", return_value=ANSWER) as ask, mock.patch.object(ideas, "ensure") as ensure:
        assert R.main(["all"]) == 0
    assert ask.call_count == 2 and ensure.called
    t = G.load_tracker()["reviews"]
    assert [r["id"] for r in t] == ["5001", "5002", "5000"]  # each old one got an id, above the newest
    assert [r["feedback"]["status"] for r in t] == ["done"] * 3
    # read side by side: whichever lands second drops the same idea again
    got = sorted([c["id"] for r in t[:2] for c in r["feedback"]["drill_changes"]])
    assert got in (["5001-0"], ["5002-0"])
    with mock.patch.object(S, "ask", return_value=ANSWER), mock.patch.object(ideas, "ensure"):
        assert R.main(["5000"]) == 0 and R.main(["nope"]) == 1 and R.main([]) == 1
    with mock.patch.object(R.sys, "argv", ["x", "nope"]), mock.patch.object(ideas, "ensure"):
        assert R.main() == 1
    # while it runs, the app sees Claude reading it
    G.save_tracker({"reviews": [old]})

    def seen(text: str) -> None:
        assert G.load_tracker()["reviews"][0]["feedback"] == {"status": "pending"}
    with mock.patch.object(S, "ask", side_effect=seen), mock.patch.object(ideas, "ensure"):
        assert R.main(["all"]) == 0
