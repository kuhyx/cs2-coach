"""tools/dmstrip.py: the DM moving-share strip's lines and its read-only poll of the coach."""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("dmstrip", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)


def live(**rules) -> dict:
    return {"drill": "dm", "evidence": {"rules": rules}}


def test_lines_for_a_dm_session() -> None:
    assert dmstrip.lines(None) is None and dmstrip.lines({"drill": "flow"}) is None
    assert dmstrip.lines(live()) == ("Moving first shots: waiting for your first shots",)
    one = dmstrip.lines(live(moving_pct=40.3, first_shots=77))
    assert one == ("Moving first shots 40 % (77 shots)",)
    two = dmstrip.lines(live(moving_pct=40.3, first_shots=77, recent={"n": 20, "moving_pct": 60.0, "fault_n": 11}))
    assert two[1] == "last 20: 60 % moving, mid-strafe 11"


def test_poll_reads_the_coach_and_survives_its_failures(monkeypatch) -> None:
    def run(out):
        return lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=out)
    monkeypatch.setattr(dmstrip.subprocess, "run", run(json.dumps({"drill": "dm"})))
    assert dmstrip.poll() == {"drill": "dm"}
    monkeypatch.setattr(dmstrip.subprocess, "run", run("[]"))
    assert dmstrip.poll() is None
    monkeypatch.setattr(dmstrip.subprocess, "run", run("not json"))
    assert dmstrip.poll() is None


def test_one_sentence() -> None:
    assert dmstrip.one(("Moving first shots 40 % (77 shots)", "last 20: 60 % moving, mid-strafe 11")) == "Moving 40 % · last 20: 60 %"
    assert dmstrip.one(("Moving first shots: waiting for your first shots",)) == "Moving: waiting for your first shots"
