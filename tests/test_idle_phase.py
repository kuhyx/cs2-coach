"""coach.idlephase (idea 1797684198-4): his idle shots split by the plugin's phase at each press."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

from coach import idlephase, review, serverdrills
from coach.paths import ROOT

PHASES = [(100.0, "idle"), (110.0, "rep"), (120.0, "pause"), (123.0, "wait"), (130.0, "rep"), (140.0, "dead"),
          (145.0, "pause"), (150.0, "done"), (160.0, "none")]
ROWS = [{"t": 120.0, "secs": 10.0, "result": "lost", "shots": 3, "idle": 4, "idle_fired": 0},
        {"t": 140.0, "secs": 10.0, "result": "won", "shots": 2, "idle": 5, "idle_fired": 0}, {"t": 151.0, "event": "timeup", "idle": 9}]


def write(folder: Path, rows: list[tuple[float, str]], sid: str = "s") -> None:
    (folder / "phases.jsonl").write_text("\n".join(json.dumps({"t": t, "session": sid, "phase": p}) for t, p in rows) + "\nnot json\n[1]\n"
                                         + json.dumps({"t": "x", "session": sid, "phase": "pause"}) + "\n"
                                         + json.dumps({"t": 1, "session": "other", "phase": "pause"}) + "\n")


def test_reads_one_sessions_lines_in_order(tmp_path: Path) -> None:
    assert idlephase.phases(tmp_path / "none.jsonl", "s") == []
    write(tmp_path, PHASES[::-1])
    assert idlephase.phases(tmp_path / "phases.jsonl", "s") == PHASES


def test_split_by_phase_at_each_press() -> None:
    by = idlephase.split([99.0, 105.0, 119.9, 121.0, 122.0, 125.0, 135.0, 141.0, 146.0, 155.0, 170.0, 111.0], PHASES)
    # 99 (before the first change), 105 (idle), 155 (done), 170 (none): loading; 119.9, 135, 111: a rep's phase, outside a window
    assert by == {"pause": 3, "wait": 1, "dead": 1, "loading": 4, "rep": 3}
    assert idlephase.split([], PHASES) == {"pause": 0, "wait": 0, "dead": 0, "loading": 0}


def test_judge_sets_split_line_and_flag(tmp_path: Path) -> None:
    write(tmp_path, PHASES)
    clicks = [(105.0, "b+", "1"), (115.0, "b+", "1"), (121.0, "b+", "1"), (122.0, "b+", "1"), (122.5, "b+", "2"),
              (125.0, "b+", "1"), (141.0, "b+", "1"), (141.5, "b-", "1"), (155.0, "b+", "1")]
    ev: dict = {}
    idlephase.judge(ev, ROWS, clicks, tmp_path, "s")
    # 115 is inside the first rep's window (109.8 .. 120.2): no idle press
    assert ev["idle_by"] == {"pause": 2, "wait": 1, "dead": 1, "loading": 2}
    assert ev["idle_line"] == "idle shots 6: pause 2, wait 1, dead 1, loading 2; plugin counted 9 presses, 0 fired"
    assert "idle_flag" not in ev
    many = [(121.0 + i * 0.01, "b+", "1") for i in range(21)]
    ev = {}
    idlephase.judge(ev, ROWS, many, tmp_path, "s")
    assert ev["idle_by"]["pause"] == 21 and ev["idle_flag"].startswith("clip 0 not applied? pause 21, wait 0")
    assert "dry clicks" in ev["idle_flag"]
    ev = {}
    idlephase.judge(ev, [ROWS[0] | {"idle_fired": 2}], [(124.0 + i * 0.01, "b+", "1") for i in range(21)], tmp_path, "s")
    assert ev["idle_by"]["wait"] == 21 and ev["idle_flag"] == "clip 0 not applied: 2 shots went off between reps"
    assert "fired" in ev["idle_line"]


def test_judge_without_a_timeline_leaves_the_evidence(tmp_path: Path) -> None:
    ev: dict = {}
    idlephase.judge(ev, ROWS, [(1.0, "b+", "1")], tmp_path, "s")
    assert ev == {}


def test_evidence_calls_it_for_peeks_only(tmp_path: Path) -> None:
    write(tmp_path, PHASES)
    clicks = [(105.0, "b+", "1"), (125.0, "b+", "1"), (130.5, "b+", "1")]
    for drill, want in (("peeks", True), ("xhair", False)):
        ev = {"shots": 3, "need_shots": 1, "seen_map": True, "ok_time": True}
        with mock.patch.object(serverdrills, "rows", return_value=ROWS), mock.patch.object(serverdrills, "folder", return_value=tmp_path):
            serverdrills.evidence(drill, ev, "s", [(0.0, 200.0)], "head_first_pct", clicks)
        assert ("idle_by" in ev) is want


def test_review_facts() -> None:
    assert idlephase.facts([]) == [] and idlephase.facts([{"evidence": None}, {"evidence": {"idle_shots": 3}}]) == []
    h = [{"evidence": {"idle_line": "old"}}, {"evidence": {"idle_line": "idle shots 9: pause 9", "idle_flag": "clip 0 not applied? x"}}]
    assert idlephase.facts(h) == ["idle shots 9: pause 9", "plugin build: clip 0 not applied? x"]
    assert idlephase.facts([{"evidence": {"idle_line": "idle shots 1"}}]) == ["idle shots 1"]
    d = {"id": "peeks", "name": "Peeks", "metric": "m", "target": 1, "minutes": 1, "min_shots": 1}
    facts, _ = review.drill(d, h, [])
    assert "idle shots 9: pause 9" in facts


def test_the_plugin_logs_the_phases_without_a_hud_line() -> None:
    d = ROOT / "plugins" / "PeekReplay"
    main, ph = (d / "PeekReplay.cs").read_text(), (d / "PeekReplay.Phases.cs").read_text()
    assert main.count("        Phases();\n        if (_phase is not (Phase.Replay or Phase.Fight)) Unarmed();") == 1
    for label in ("rep", "dead", "none"):
        assert f'"{label}"' in ph
    assert 'Path.Combine(_d.Dir, "phases.jsonl")' in ph and "_d.Hud" not in ph and "Flash" not in ph
    assert "idle_by" in (ROOT / "coach" / "history.py").read_text()
