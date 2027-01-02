"""coach.reviewinput and coach.reviewask: a review's input fits Claude's context; an answer with no JSON says why."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import ideas, reviewask, reviewinput as R, sessionreview as S

T0 = time.mktime(time.strptime("2026-12-18_160604", "%Y-%m-%d_%H%M%S"))


def xhair_row(n: int) -> dict:
    """A row shaped like review 1797606364's (xhair, 31 fields, about 590 bytes)."""
    return {"t": T0 + 5 * n, "session": "1797606346-de_dust2", "map": "de_dust2", "spot": n % 12,
            "label": f"Bombsite B vs Hole {n % 12}", "result": ("height", "won", "slow")[n % 3], "won": n % 3 == 1,
            "off_deg": 3.3 + n % 7, "height_off": -12.1, "side_off": 1.1, "match_deg": 26.2, "hits": n % 2,
            "head_hits": 0, "react_s": None if n % 4 else 0.31, "draw_s": 1, "secs": 0.5, "weapon": "weapon_ak47",
            "engage": "you saw him", "kind": "flick", "grace": 0.5, "start_off": 7.6, "seen_t": 0.02,
            "start_visible": True, "trigger_s": None, "on_deg": 1.94, "shots": 0, "first_head": None, "run_len": 5,
            "sight": "trace", "spotted_not_visible": 0, "hidden_s": 0} | ({"hint": {"x": n}} if n % 4 == 0 else {})


def idea(n: int, drill: str) -> dict:
    return {"id": f"1797{n}-0", "drill": drill, "title": f"idea {n} " + "w" * 120, "fate": "done", "change": "c" * 200}


def test_a_session_review_of_254_rows_and_235_ideas_fits_claudes_context(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review 1797606364 sent 254 KB (rows 149 KB, earlier ideas 75 KB): Claude read it up to his 120k context
    cap, was stopped with no answer, and the review failed "ValueError: substring not found"."""
    rec = {"drill": "xhair", "date": "2026-12-18", "started": T0, "ended": T0 + 1440,
           "rows": [xhair_row(n) for n in range(254)], "evidence": {"guns_t": [[T0 + n, "ak47"] for n in range(300)]}}
    prior = [idea(n, ("xhair", "peeks", "dm", "review (xhair)")[n % 4]) for n in range(235)]
    monkeypatch.setattr(S, "brief", lambda rec, firsts, stops: {"session": rec, "frames": []})
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    monkeypatch.setattr(S.ideas, "earlier", lambda *a, **k: prior)
    with mock.patch.object(S, "ask", return_value=None) as ask:
        S.review(rec)
    text = ask.call_args[0][0]
    assert len(json.dumps(rec)) > 150000 and len(text.encode()) < 61700  # about 25k tokens, not 110k (+500 B: coach.hudrule, +600 B: coach.onechange)
    rows = (S.REVIEWS / str(int(T0)) / "session.rows.jsonl").read_text().splitlines()
    assert [json.loads(r) for r in rows] == rec["rows"]  # every row, for Grep
    assert "Bombsite B vs Hole" in text and '"won"' in text  # the summary in their place
    assert text.count('"drill":"xhair"') == 59 and text.count('"drill":"review (xhair)"') == 58
    other = (S.REVIEWS / str(int(T0)) / "earlier_ideas.jsonl").read_text().splitlines()
    assert len(other) == 118 and f"The 118 earlier ideas of the other drills, one JSON line each: {S.REVIEWS}" in text


def test_shrink_moves_the_largest_lists_first(tmp_path: Path) -> None:
    b = {"session": {"rows": [{"a": n, "b": "x" * 40, "c": None if n % 2 else [n]} for n in range(200)]},
         "frames": [{"file": "f" * 3000}], "small": [1, 2], "times": [[n, n + 0.5] for n in range(400)], "p": tmp_path}
    out = R.shrink(b, tmp_path / "r", budget=8000)
    assert out["frames"] == b["frames"] and out["small"] == [1, 2] and out["p"] == str(tmp_path)  # kept
    rows = out["session"]["rows"]
    assert rows["n"] == 200 and rows["moved_to"] == str(tmp_path / "r" / "session.rows.jsonl")
    assert rows["fields"]["a"] == {"n": 200, "mean": 99.5, "min": 0, "max": 199}
    assert rows["fields"]["b"] == {"n": 200, "distinct": 1, "top": [["x" * 40, 200]]}
    assert rows["fields"]["c"]["distinct"] == 101 and rows["fields"]["c"]["top"][0] == ["None", 100]
    assert out["times"]["first"] == ["[0, 0.5]", "[1, 1.5]"] and out["times"]["last"][-1] == "[399, 399.5]"
    assert len((tmp_path / "r" / "times.jsonl").read_text().splitlines()) == 400
    assert R.shrink(b, tmp_path / "s", budget=10 ** 6) == json.loads(json.dumps(b, default=str))  # small: as it was
    assert R.shrink({"frames": [{"file": "f" * 9000}]}, tmp_path / "t", budget=100)["frames"][0]["file"] == "f" * 9000


def test_a_line_over_2000_characters_is_broken(tmp_path: Path) -> None:
    R.shrink({"x": ["y" * 4500]}, tmp_path, budget=10)
    assert [len(ln) for ln in (tmp_path / "x.jsonl").read_text().splitlines()] == [2000, 2000, 502]


def test_earlier_ideas_small_stay_whole(tmp_path: Path) -> None:
    prior = [idea(1, "dm")]
    assert R.earlier(prior, "xhair", tmp_path) == ideas.context(prior) and not (tmp_path / "earlier_ideas.jsonl").exists()
    text = R.earlier([idea(n, "dm") for n in range(60)], "xhair", tmp_path)
    assert text.startswith(f"\n\n{ideas.ASK}\n[]\nThe 60 earlier ideas")  # none of his drill: the ask still stands


def done(out: str, err: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], 0, out, err)


def test_an_answer_without_json_says_what_claude_said(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CC_CONTINUE_HANDOFF_DIR", "/tmp/handoff")  # a review started by todoImplementer's agent
    stopped = json.dumps({"type": "result", "subtype": "success", "num_turns": 13, "result": ""})
    with mock.patch.object(reviewask.subprocess, "run", return_value=done(stopped, "context 123k >= 120k cap")) as run:
        assert reviewask.ask("p") is None
    assert reviewask.WHY["error"] == "no JSON object in Claude's answer (success, 13 turns): context 123k >= 120k cap"
    assert run.call_args[1]["env"]["CC_CONTINUE"] == "0"  # his cap hook never starts a session in its place
    assert "CC_CONTINUE_HANDOFF_DIR" not in run.call_args[1]["env"]  # nor writes a handoff for the runner's
    with mock.patch.object(reviewask.subprocess, "run", return_value=done(json.dumps({"result": "I read it all."}))):
        assert reviewask.ask("p") is None
    assert reviewask.WHY["error"] == "no JSON object in Claude's answer (None, None turns): I read it all."
    with mock.patch.object(reviewask.subprocess, "run", return_value=done(json.dumps({"result": ""}))):
        assert reviewask.ask("p") is None and reviewask.WHY["error"].endswith(": empty")
    with mock.patch.object(reviewask.subprocess, "run", return_value=done(json.dumps({"result": None}))):
        assert reviewask.ask("p") is None and reviewask.WHY["error"].startswith("TypeError")
