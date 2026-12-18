"""coach.pluginready: on the flow drill's map with no StrafeFlow ready row (review 1797520644: 103 s
on a map where the plugin never ran), the coach warns him once and records "no_plugin"."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest import mock

import pytest
import test_practice_flow  # its fixtures; a module import, so its tests are not collected twice here

from coach import history, pluginready, serverdrills
from coach import practice as P

SEND = pluginready._send  # the real one (conftest swaps it out for every test)


def _rows(dest: Path, *rows: dict) -> None:
    (dest / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture
def srv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(serverdrills, "folder", lambda drill: tmp_path)
    return tmp_path


def test_only_flow_writes_a_ready_row() -> None:
    assert pluginready.checked("flow") is serverdrills.DRILLS["flow"]
    assert pluginready.checked("peeks") is None and pluginready.checked("dm") is None


def test_ready_is_this_sessions_ready_row(srv: Path) -> None:
    a = {"drill": "flow", "server": "s1"}
    assert not pluginready.ready(a)  # no results yet
    _rows(srv, {"session": "s0", "event": "ready"}, {"session": "s1", "result": "clean"})
    assert not pluginready.ready(a)  # another session's, and a stop is no ready row
    _rows(srv, {"session": "s1", "event": "ready"})
    assert pluginready.ready(a)
    assert not pluginready.ready(a | {"server": None})  # the console fallback: no plugin at all


def test_evidence_after_ready_s_on_the_map(srv: Path) -> None:
    a = {"drill": "flow", "server": None}
    on = {"seen_map": True, "wins": [[100, 120]]}
    assert pluginready.evidence(a, on, 100 + pluginready.READY_S - 1) == {"no_plugin": False}  # still loading
    assert pluginready.evidence(a, on, 100 + pluginready.READY_S) == {"no_plugin": True}
    assert pluginready.evidence(a, {"seen_map": False, "wins": []}, 500) == {}  # not on the map yet
    assert pluginready.evidence(a, {"seen_map": True, "wins": []}, 500) == {}
    assert pluginready.evidence({"drill": "peeks", "server": None}, on, 500) == {}  # no ready row to wait for
    _rows(srv, {"session": "s1", "event": "ready"})
    assert pluginready.evidence(a | {"server": "s1"}, on, 500) == {"no_plugin": False}


def test_warn_once() -> None:
    saved: list[dict] = []
    a = {"drill": "flow"}
    with mock.patch.object(pluginready, "_send") as send:
        assert not pluginready.warn(a, {"no_plugin": False}, saved.append)
        assert not pluginready.warn({"drill": "peeks"}, {"no_plugin": True}, saved.append)
        assert pluginready.warn(a, {"no_plugin": True}, saved.append)
        assert not pluginready.warn(a, {"no_plugin": True}, saved.append)  # once per session
    assert saved == [a] and a["no_plugin_t"]
    send.assert_called_once()
    assert send.call_args.args[0] == "StrafeFlow isn't running: relaunch from the coach"


def test_send_is_a_desktop_notification() -> None:
    with mock.patch.object(subprocess, "run") as run:
        SEND("head", "body")
    assert run.call_args.args[0][0] == "notify-send" and run.call_args.args[0][-2:] == ["head", "body"]
    for err in (OSError("no notify-send"), subprocess.TimeoutExpired("notify-send", 5)):
        with mock.patch.object(subprocess, "run", side_effect=err):
            SEND("head", "body")  # no desktop: nothing


def test_the_ready_row_is_no_rep(srv: Path) -> None:
    _rows(srv, {"t": 1.0, "session": "s1", "event": "ready"})
    ev = {"shots": 0, "need_shots": 0, "seen_map": True, "ok_time": False, "ok_shots": True, "verified": False,
          "active_min": 1, "inputs": True}
    serverdrills.evidence("flow", ev, "s1", [], "clean_pct")
    assert (ev["log_lines"], ev["ask_score"]) == (0, True)


def test_history_records_no_plugin(tmp_path: Path) -> None:
    act = tmp_path / "active.json"
    off = {"seen_map": True, "verified": False, "countable": True, "active_min": 2, "no_plugin": True}
    for why, ev, want in (("dropped", off, "no_plugin"), ("partial", off, "no_plugin"),
                          ("dropped", off | {"no_plugin": False}, "dropped"), ("stale", off, "stale"),
                          ("logged", off | {"verified": True}, "logged")):
        act.write_text(json.dumps({"drill": "flow", "date": "2026-12-17", "started": 1.0, "server": None}))
        row = history.record(act, why, lambda a, ev=ev: ev)  # type: ignore[misc]
        assert row is not None and row["why"] == want
    assert history.load()[0]["evidence"]["no_plugin"] is True
    assert history.played()["2026-12-17"]["flow"] >= 2  # his minutes still paid the lock


class TickTest(test_practice_flow.FlowTest):
    """A flow session on the console fallback (no server, so no StrafeFlow): warned, then no_plugin."""

    def on_map(self, n: int) -> None:
        for _ in range(n):
            P.on_gsi(test_practice_flow.GSI)
        rows = [json.loads(x) for x in P.SAMPLES.read_text().splitlines()]
        for i, s in enumerate(rows):
            s["t"] = self.t0 + 5 + i * 10
        P.SAMPLES.write_text("".join(json.dumps(s) + "\n" for s in rows))

    def test_warned_once_then_recorded_as_no_plugin(self) -> None:
        self.active("flow", minutes=5, ready_t=None)
        self.on_map(4)
        with mock.patch.object(pluginready, "_send") as send:
            P.tick()
            P.tick()
        send.assert_called_once()
        self.assertTrue(P._load_active()["no_plugin_t"])
        self.assertTrue(P.live()["evidence"]["no_plugin"])  # type: ignore[index]
        P.abort()
        self.assertEqual(history.load()[-1]["why"], "no_plugin")

    def test_not_on_the_map_yet_no_warning(self) -> None:
        self.active("flow", minutes=5, ready_t=None)
        with mock.patch.object(pluginready, "_send") as send:
            P.tick()
        send.assert_not_called()
        self.assertNotIn("no_plugin", P.evidence(P._load_active()))
