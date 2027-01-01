"""coach.sessionreview: Claude's review after each session and his picks (no real claude, systemd or ffmpeg)."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from unittest import mock

import pytest

from coach import claudegate
from coach import sessionreview as S

T0 = time.mktime(time.strptime("2026-12-15_200000", "%Y-%m-%d_%H%M%S"))
REC = {"drill": "spray", "date": "2026-12-15", "started": T0, "ended": T0 + 600, "rows": [{"spot": 1}]}
ANSWER = {"summary": "ok", "right": ["a"], "wrong": ["b"], "improve": ["c"], "drills": [],
          "drill_changes": [{"drill": "spray", "title": "t", "why": "w", "change": "c"}, "junk"]}


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(S, "VIDEOS", tmp_path / "videos")
    monkeypatch.setattr(S, "INPUTS", tmp_path / "inputs")
    monkeypatch.setattr(S.recording, "DRILL_DEMOS", tmp_path / "demos")
    monkeypatch.setattr(S.history, "HISTORY", tmp_path / "h.jsonl")
    for k in ("REVIEWS", "DECISIONS", "QUEUE"):
        monkeypatch.setattr(S, k, tmp_path / k.lower())
    monkeypatch.setattr(S, "REVIEWS", tmp_path / "reviews")
    return tmp_path


def done(out: str = "", rc: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], rc, out, "")


def test_video_and_demo_found_by_their_time_stamps(env: Path) -> None:
    assert S.find_video(REC) is None and S.find_demo(REC) is None
    (env / "videos").mkdir()
    for n in ("2026-12-15_195000_x.mkv", "2026-12-15_195930_spray.mkv", "notes.mkv"):
        (env / "videos" / n).touch()
    assert S.find_video(REC).name == "2026-12-15_195930_spray.mkv"
    (env / "videos" / "2026-12-15_200500_x.mkv").touch()  # another drill's, in the session
    (env / "videos" / "2026-12-15_201000_spray.mkv").touch()  # the next spray's, at its end
    assert S.find_video(REC).name == "2026-12-15_195930_spray.mkv"  # its drill's (review 1797520982)
    assert S.find_video(REC | {"drill": "dm"}).name == "2026-12-15_200500_x.mkv"  # none of its drill: any
    (env / "demos").mkdir()
    for n in ("cs2coach_spraydrill_20261215_200010.dem", "cs2coach_x_bad.dem", "cs2coach_y_20261215_230000.dem"):
        (env / "demos" / n).touch()
    assert S.find_demo(REC).name == "cs2coach_spraydrill_20261215_200010.dem"
    shot = REC | {"rows": [], "evidence": {"shots": 3}}
    assert S.find_demo(shot).name == "cs2coach_spraydrill_20261215_200010.dem"
    assert S.find_demo(REC | {"rows": [], "evidence": {"shots": 0}}) is None  # no rep: deleted (1797519256-2)
    assert S.find_demo(shot) is None and not (env / "demos" / "cs2coach_spraydrill_20261215_200010.dem").exists()


def test_demo_numbers(env: Path) -> None:
    assert S.demo_numbers(None) is None
    with mock.patch("coach.analyze.analyze", return_value={"kills": 3, "adr": 1}), \
            mock.patch("coach.ingest.steamid64", return_value="7"):
        assert S.demo_numbers(env / "d.dem")["kills"] == 3
    with mock.patch("coach.analyze.analyze", side_effect=KeyError("x")), \
            mock.patch("coach.ingest.steamid64", return_value="7"):
        assert S.demo_numbers(env / "d.dem") is None


def test_brief_and_prompt(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S, "DRILLS", env / "none.json")
    assert S._drill("spray") is None
    S.history.HISTORY.write_text(json.dumps(REC | {"started": 1}) + "\n" + json.dumps(REC) + "\n")
    (env / "inputs").mkdir()
    (env / "inputs" / "a.csv.gz").touch()
    (env / "demos").mkdir()
    (env / "demos" / "cs2coach_spraydrill_20261215_200010.dem").touch()
    monkeypatch.setattr(S, "demo_numbers", lambda d: {"kills": 1})
    with mock.patch.object(S.inputs, "analyze_log_window", return_value={"moving_pct": 9}) as an:
        firsts: list = []
        stops: dict = {}
        b = S.brief(REC, firsts, stops)
    assert an.call_args[0][1] == [(T0, T0 + 600)] and an.call_args[0][2] is firsts  # the frames' first shots
    assert an.call_args[1] == {"stop_at": stops} and an.call_args[1]["stop_at"] is stops
    with mock.patch.object(S.dmshots, "first", return_value={"moving_pct": 3}) as an:
        assert S.brief(REC | {"drill": "dm"}, [])["first_shots"] == {"moving_pct": 3}  # as dmdrill.judge: the speed replay
    assert an.call_args[0][1] == [(T0, T0 + 600)]
    assert (b["first_shots"], b["demo"]["numbers"], len(b["before"])) == ({"moving_pct": 9}, {"kills": 1}, 1)
    assert "frames" not in b  # review() adds them
    with mock.patch.object(S.inputs, "analyze_log_window", return_value={"moving_pct": 1}) as an:
        assert S.brief(REC | {"evidence": {"wins": [[T0 + 5, T0 + 99]]}}, [])["first_shots"] == {"moving_pct": 1}
        assert an.call_args[0][1] == [(T0 + 5, T0 + 99)]  # only on the map, not menu clicks
        b = S.brief(REC | {"evidence": {"wins": []}}, [])  # a DM never queued
    assert (b["first_shots"], b["first_shots_note"]) == (None, "not measured: he was never on the drill map")
    monkeypatch.setattr(S, "INPUTS", env / "gone")
    monkeypatch.setattr(S, "DRILLS", Path(__file__).parents[1] / "drills" / "drills.json")
    b = S.brief(REC | {"started": T0 + 9000, "ended": T0 + 9600}, [])
    assert b["demo"] is None and b["drill"]["id"] == "spray"
    assert "drill_changes" in S.prompt(b) and '"spray"' in S.prompt(b) and '"moments"' in S.prompt(b)
    with mock.patch.object(S.inputs, "analyze_log_window") as an:  # flow: A-D only, the knife out
        b = S.brief(REC | {"drill": "flow", "evidence": {"wins": [[T0, T0 + 99]]}}, [])
    an.assert_not_called()
    assert (b["first_shots"], b["first_shots_note"]) == (None, "knife, not counted: a drill without shooting")


def test_ask_reads_the_json_in_claudes_answer() -> None:
    res = json.dumps({"result": "Here:\n" + json.dumps(ANSWER) + "\nbye"})
    with mock.patch.object(S.subprocess, "run", return_value=done(res)) as run:
        assert S.ask("p") == ANSWER
    assert "--disallowedTools" in run.call_args[0][0]
    for out in ("not json", json.dumps({"result": "no object"}), json.dumps({"result": "[1] {}"[4:] + "[]"})):
        with mock.patch.object(S.subprocess, "run", return_value=done(out)):
            assert S.ask("p") in (None, {})
    with mock.patch.object(S.subprocess, "run", return_value=done(json.dumps({"result": '{"a": [1]} '}))):
        assert S.ask("p") == {"a": [1]}
    with mock.patch.object(S.subprocess, "run", return_value=done(json.dumps({"result": "x [1] y"}))):
        assert S.ask("p") is None


def test_review_queue_choices(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def brief(rec: dict, firsts: list, stops: dict) -> dict:
        firsts.append((T0 + 50, "moving"))
        stops[T0 + 50] = 90
        return {"first_shots": {"early_t": [(T0 + 50, "after a tap")], "speed_t": [(T0 + 50, 120, 76)]}} if rec["started"] == T0 else {}
    grabs = []
    monkeypatch.setattr(S, "brief", brief)
    monkeypatch.setattr(S, "find_video", lambda rec: env / "v.mkv")
    monkeypatch.setattr(S.reviewframes, "frames", lambda *a, **k: grabs.append(a + (k,)) or [{"file": "f01.jpg", "t": 1.0}])
    monkeypatch.setattr(S.reviewframes, "duration", lambda mkv: 600.0)
    answer = ANSWER | {"moments": [{"t": 700, "title": "late"}, {"t": 30, "title": "peek", "shapes": [
        {"kind": "rect", "x": 0.4, "y": 0.4, "w": 0.2, "h": 0.1}]}]}
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(answer))) as ask:
        f = S.review(REC | {"evidence": {"deaths_t": [T0 + 70], "kills_t": [T0 + 51], "guns_t": [[T0, "ak47"]]}})
    assert '"f01.jpg"' in ask.call_args[0][0] and '"frames_gun_mismatch": 0' in ask.call_args[0][0]  # the frames in the brief
    assert "early_t" not in ask.call_args[0][0] and "speed_t" not in ask.call_args[0][0]  # its times go to the stills alone
    assert grabs[0][1:5] == (S.REVIEWS / f"{int(T0)}", 600.0, [(T0 + 50, "moving")], [T0 + 70])  # at his duels
    assert grabs[0][-1] == {"stops": {T0 + 50: 90}, "kills": [T0 + 51], "guns": [[T0, "ak47"]],
                            "evs": None, "spread": True, "gap": S.reviewframes.GAP_S, "reps": [], "early": [(T0 + 50, "after a tap")], "speeds": [(T0 + 50, 120, 76)]}  # each frame's shot; at his duels
    r = json.loads(f.read_text())
    assert (r["status"], r["video"], r["review"]["drill_changes"][0]["id"]) == ("done", str(env / "v.mkv"), f"{int(T0)}-0")
    assert r["video_s"] == 600.0 and [m["title"] for m in r["review"]["moments"]] == ["peek"]
    assert S.decisions()[f"{int(T0)}-0"]["choice"] == "implement"  # he accepts every idea: on the queue
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    with mock.patch.object(S, "ask", return_value=json.loads(json.dumps(answer))) as ask:
        again = json.loads(S.review(REC | {"started": T0 + 2}).read_text())["review"]
    assert again["moments"] == [] and again["drill_changes"] == []  # a repeat of an earlier idea is dropped
    assert "EARLIER IDEAS" in ask.call_args[0][0] and f'"{int(T0)}-0"' in ask.call_args[0][0]
    (S.REVIEWS / f"{int(T0) + 2}.json").unlink()
    with mock.patch.object(S, "ask", return_value=None):
        assert json.loads(S.review(REC | {"started": T0 + 1}).read_text())["status"] == "failed"
    (S.REVIEWS / "bad.json").write_text("{")
    assert [x["status"] for x in S.load()] == ["failed", "done"]
    sug = f"{int(T0)}-0"
    with pytest.raises(ValueError):
        S.decide(sug, "maybe")
    with pytest.raises(ValueError):
        S.decide("nope", "skip")
    S.decide(sug, "change", "  only on dust2 ")
    q = S.QUEUE.read_text()
    assert f"[{sug}] spray: t" in q and "kuhy's changes: only on dust2" in q
    assert S.load()[1]["review"]["drill_changes"][0]["choice"] == "change"
    S.decide(sug, "skip")
    assert "[" not in S.QUEUE.read_text()
    S.decide(sug, "implement")
    assert "kuhy's changes" not in S.QUEUE.read_text() and sug in S.QUEUE.read_text()
    S.QUEUE.write_text(S.QUEUE.read_text() + "Done: abc123\n")
    S.decide(sug, "implement")
    assert S.QUEUE.read_text().count("Done: abc123") == 1  # Claude's mark survives his next pick
    assert "Change:" not in S.QUEUE.read_text()  # a finished entry: its title and the mark only
    S.QUEUE.write_text(S.QUEUE.read_text().replace("Done: abc123", "Skipped (kuhy: no)"))
    S.decide(sug, "implement")
    assert S.QUEUE.read_text().count("Skipped (kuhy: no)") == 1
    S.DECISIONS.write_text("[]")
    assert S.decisions() == {}


def test_queue_starts_a_unit(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()  # conftest's fence on queue
    monkeypatch.setattr(claudegate, "PAUSE", env / "pause.json")  # not his pause nor his live usage, again
    monkeypatch.setattr(claudegate, "PROBE", env / "probe.json")
    monkeypatch.setattr(S, "REVIEWS", env / "reviews")
    assert not S.queue(None) and not S.queue(REC | {"ended": T0 + 30})
    with mock.patch.object(S.subprocess, "run", return_value=done()) as run:
        assert S.queue(REC)
    assert f"--unit=cs2-coach-review-{int(T0)}" in run.call_args[0][0]
    assert json.loads((env / "reviews" / f"{int(T0)}.json").read_text())["status"] == "pending"


def test_settle_and_main(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    up = iter([True, False])
    monkeypatch.setattr(S.peekserver, "running", lambda: next(up, False))
    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    with mock.patch.object(S.subprocess, "run", return_value=done(rc=3)), \
            mock.patch.object(S.recording, "collect") as collect:
        S.settle()
    collect.assert_called_once()
    assert S.main(["123"]) == 1  # no such session
    S.history.HISTORY.write_text(json.dumps(REC) + "\n")
    with mock.patch.object(S, "settle"), mock.patch.object(S, "review") as rv:
        assert S.main([str(int(T0))]) == 0
    rv.assert_called_once()
    with mock.patch.object(S.sys, "argv", ["x", "1"]):
        assert S.main() == 1


def test_prompt_cut_to_15_kb_the_rest_in_a_file(env: Path) -> None:
    assert S.fit("short") == "short"
    big = "ASK FIRST\n" + json.dumps({"rows": ["r" * 900] * 200})  # a 180 KB session (review 1797711430: 163 KB)
    p = S.fit(big)
    assert len(p.encode()) <= S.LIMIT and p.startswith("ASK FIRST")
    f = Path(p[p.index("is /") + 3:p.index(".txt") + 4])
    lines = f.read_text().splitlines()
    assert max(map(len, lines)) <= S.LINE and "".join(lines[1:]) == big.split("\n", 1)[1]  # the whole input
    assert S.fit("é" * 20000).endswith("before you answer.]")  # cut at a byte, never mid character
    with mock.patch.object(S.subprocess, "run", return_value=done(json.dumps({"result": "{}"}))) as run:
        S.ask(big)
    assert run.call_args[1]["input"] == p and big not in run.call_args[0][0]  # on stdin, never one 128 KB argument


def test_a_failed_review_says_why_and_goes_to_todoimplementer(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from coach import plan
    monkeypatch.setattr(S, "brief", lambda rec, firsts, stops: {})
    monkeypatch.setattr(S, "find_video", lambda rec: None)
    with mock.patch.object(S.subprocess, "run", side_effect=OSError(7, "Argument list too long")):
        r = json.loads(S.review(REC).read_text())
    assert (r["status"], r["error"]) == ("failed", "OSError: [Errno 7] Argument list too long")
    assert [c["title"] for c in plan.changes()] == [f"Failed: Session review {int(T0)}"]
    assert "Argument list too long" in plan.changes()[0]["why"]
    assert S.failed(str(int(T0)), "Session review", "again") is None  # once queued, not again
    with mock.patch.object(plan, "add", side_effect=ValueError("x")):
        assert S.failed("9", "Session review", None) is None
    with mock.patch.object(S.subprocess, "run", return_value=done(json.dumps({"result": "[1]"}))):
        assert S.ask("p") is None and S.WHY["error"] == "no JSON object in Claude's answer (None, None turns): [1]"
    with mock.patch.object(S.subprocess, "run", return_value=done(json.dumps({"result": "{1: 2}"}))):
        assert S.ask("p") is None and S.WHY["error"].startswith("JSONDecodeError")


def test_demo_numbers_survive_a_demo_without_him(env: Path) -> None:
    with mock.patch("coach.analyze.analyze", side_effect=SystemExit("player 7 not found in x.dem")), \
            mock.patch("coach.ingest.steamid64", return_value="7"):
        assert S.demo_numbers(env / "d.dem") is None  # review 1797611987 died here, pending since 12-18
