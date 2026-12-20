"""coach.changes: the changes since he last played a drill, his rating of each, his rejections in the prompts."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest

from coach import changerevert, changes, history, plan, sessionreview

T0 = 1797700000.0
A, B, C, D, E = ("a" * 40, "b" * 40, "c" * 40, "d" * 40, "e" * 40)


def entry(sha: str, t: float, subject: str, files: list[str], body: str = "") -> str:
    return f"\x1e{sha}\x00{int(t)}\x00{subject}\x00{body or subject}\n\x00\n" + "\n".join(files) + "\n"


LOG = "".join([
    entry(A, T0 + 500, "Flash lineups drill: a miss's box fix comes from centred landings [1-0]",
          ["plugins/NadeDrill/LandBox.cs"], body="Flash lineups drill: long\n\nwhy [1-0]"),
    entry(B, T0 + 400, "Peeks: an off-script duel counts neither way. More", ["plugins/PeekReplay/X.cs", "coach/strafepeek.py"]),
    entry(C, T0 + 300, "infra: split files", ["plugins/DrillCore/X.cs"]),
    entry(D, T0 + 200, "Drill chat: one reply (kuhy, today)", ["plugins/DrillCore/Chat.cs"]),
    entry(E, T0 - 500, "Strafe drill: old", ["coach/strafedrill.py"]),
    "\x1ebroken\x00x\n",
])


def play(drill: str, t: float, mins: int = 5) -> dict:
    return {"drill": drill, "started": t, "evidence": {"active_min": mins}}


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    rows = [play("flashes", T0 - 900), play("flashes", T0 + 100), play("flashes", T0 + 50, 0), play("peeks", T0),
            play("match", T0), {"drill": "dm", "started": None}]
    history.HISTORY.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    monkeypatch.setattr(changes, "_log", lambda t: LOG)
    monkeypatch.setattr(changes, "_head", lambda: "head")
    monkeypatch.setattr(sessionreview, "REVIEWS", tmp_path / "rv")
    (tmp_path / "rv").mkdir()
    (tmp_path / "rv" / "1.json").write_text(json.dumps({"id": "1", "review": {"drill_changes": [
        {"id": "1-0", "title": "Box fix from centred landings only"}, {"id": "1-1"}]}}))
    return tmp_path


def test_since_is_the_session_before_the_last(env: Path) -> None:
    assert changes.since() == {"flashes": T0 - 900, "peeks": T0}


def test_state_lists_each_drills_own_changes(env: Path) -> None:
    st = changes.state()
    assert list(st) == ["flashes", "peeks"]
    fl = st["flashes"]["items"]
    assert [c["sha"] for c in fl] == [A, D]  # infra and the strafe change before his start are out
    assert fl[0]["title"] == "Box fix from centred landings only" and fl[1]["title"] == "one reply"
    assert "body" not in fl[0] and fl[0]["date"].startswith("2026")
    assert [c["sha"] for c in st["peeks"]["items"]] == [A, B, D][1:]  # its own and DrillCore's
    assert changes.body(A) == "Flash lineups drill: long\n\nwhy [1-0]" and changes.body("x") is None


def test_built_is_cached_per_head(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    changes.state()
    monkeypatch.setattr(changes, "_log", lambda t: "")
    assert changes.state()  # the same head: no new log
    monkeypatch.setattr(changes, "_head", lambda: "new")
    assert changes.state() == {}


def test_mine() -> None:
    assert changes.mine("strafe", ["coach/strafedrill.py"]) and not changes.mine("strafe", ["coach/strafeflow.py"])
    assert changes.mine("flow", ["coach/strafeflowgap.py"]) and changes.mine("dm", ["coach/dmrun.py"])
    assert changes.mine("smokes", ["drills/lineups/x.json"]) and changes.mine("dm", ["drills/drill/dm.json"])
    assert not changes.mine("strafe", ["plugins/PeekReplay/A.cs", "coach/strafepeek.py"])
    assert changes.mine("dm", ["plugins/DrillCore/A.cs", "coach/dmrun.py"])  # dm has no plugin of its own


def test_title() -> None:
    assert changes.title("Peeks: a b. c", {}) == "a b"
    assert changes.title("Rule DM's flow warm-up says both numbers: \"flow today: 2 %\" [1-2]", {}) == \
        "Rule DM's flow warm-up says both numbers"
    assert changes.title("A long area with \"quotes\" in it: x", {}) == 'A long area with "quotes" in it'
    assert changes.title("x: " + "w" * 200, {}).endswith("…") and len(changes.title("x: " + "w" * 200, {})) == 120
    assert changes.title("Lineups: x [1-0]", {"1-0": "T"}) == "T"


def test_log_and_head_read_git(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    with mock.patch.object(changes.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "out\n")) as run:
        assert changes._log(T0) == "out\n" and changes._head() == "out"
    assert f"--since=@{int(T0)}" in run.call_args_list[0][0][0]
    with mock.patch.object(changes.subprocess, "run", side_effect=OSError):
        assert changes._log(T0) == "" and changes._head() == ""


def test_nothing_played_nothing_listed() -> None:
    assert changes.state() == {} and changes.commits(T0) == []


def test_rate_keeps_up_and_neutral(env: Path) -> None:
    changes.rate(A, "up")
    changes.rate(D, "neutral", "  fine ")
    assert [c["sha"] for c in changes.state()["peeks"]["items"]] == [B]
    r = changes.ratings()
    assert r[A]["rating"] == "up" and r[D]["note"] == "fine" and r[A]["drill"] == "flashes"
    assert not changes.REJECTED.exists()


def test_rate_refuses_bad_input(env: Path) -> None:
    for sha, rating, note in ((A, "meh", ""), (A, "down", "  "), ("zz", "up", "")):
        with pytest.raises(ValueError):
            changes.rate(sha, rating, note)


def test_down_reverts_and_is_remembered(env: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    started = []
    monkeypatch.setattr(changerevert, "queue", lambda sha: started.append(sha) or True)
    changes.rate(A, "down", "the box is wrong now")
    assert started == [A]
    item = changes.state()["flashes"]["items"][0]
    assert item | {"date": ""} == {"sha": A, "title": "Box fix from centred landings only", "date": "",
                                    "rating": "down", "state": "reverting", "why": ""}
    rej = json.loads(changes.REJECTED.read_text())
    assert rej["note"] == "the box is wrong now" and rej["drill"] == "flashes" and rej["sha"] == A
    changes.mark(A, state="live")
    assert changes.state()["flashes"]["items"][0]["state"] == "live"


def test_down_whose_job_did_not_start_failed(env: Path) -> None:
    changes.rate(B, "down", "no")
    assert changes.ratings()[B]["state"] == "failed" and "did not start" in changes.ratings()[B]["why"]


def test_ratings_file_that_is_no_dict() -> None:
    changes.RATINGS.write_text("[1]")
    assert changes.ratings() == {}


def test_rejected_newest_first_capped(monkeypatch: pytest.MonkeyPatch) -> None:
    assert changes.rejected() == ""
    rows = [{"drill": "flashes", "title": f"t{n}", "note": "bad " * 20} for n in range(40)]
    changes.REJECTED.write_text("\n".join(json.dumps(r) for r in rows) + "\n\n")
    out = changes.rejected()
    assert out.startswith("\n\nREJECTED BY KUHY") and out.index("t39") < out.index("t38") and "t0 " not in out
    assert len(out.encode()) < changes.REJECT_MAX + 200
    changes.REJECTED.write_text("{bad")
    assert changes.rejected() == ""


def test_plan_titles_count(env: Path) -> None:
    plan.PLANS.mkdir(parents=True)
    (plan.PLANS / "2.json").write_text(json.dumps({"id": "2", "drill_changes": [{"id": "2-0", "title": "Plan T"}]}))
    assert changes._titles()["2-0"] == "Plan T"
