"""tools/peekserver/e2e.py, the live end-to-end harness, with everything it drives faked:
no server, no install.sh, no CS2. Its sandbox, play loop, checks, cleanup and main.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest import mock

from coach import cs2ctl, gui_data, history, ledger, peekreplay, peekserver, recording, serverdrills, sessionreview, today
from coach import practice as P

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
# Run as a script, the repo root is not on sys.path: the harness puts it there itself.
with mock.patch.object(sys, "path", [p for p in sys.path if Path(p or ".").resolve() != REPO]) as _path:
    _SPEC.loader.exec_module(E2E)
    _INSERTED = _path[0]


def spot(weapon: str, health: int | None, label: str = "") -> dict:
    return {"label": label, "me": {"weapon": weapon}, "killer": {"health": health}}


class TempTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)


class HelpersTest(TempTest):
    def test_puts_the_repo_root_on_sys_path(self) -> None:
        self.assertEqual((E2E.REPO, _INSERTED), (REPO, str(REPO)))

    def test_pick_rifles_first_then_the_most_hurt_killer(self) -> None:
        ss = [spot("weapon_glock", 10, "pistol"), spot("weapon_ak47", None, "full"),
              spot("weapon_m4a1", 40, "hurt"), spot("weapon_awp", 70, "awp")]
        self.assertEqual([s["label"] for s in peekreplay.pick(ss, 3)], ["hurt", "awp", "full"])

    def test_stage_puts_the_winnable_spots_in_the_temp_dir(self) -> None:
        src = self.tmp / "src"
        src.mkdir()
        (src / f"replay_{peekreplay.TEST_MAP}.json").write_text(json.dumps([spot("weapon_glock", 10), spot("weapon_ak47", 90)]))
        with mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json"):
            opts = peekreplay.test_stage(self.tmp, 1)
        self.assertEqual(opts, {"folder": self.tmp / "peeks", "wins_needed": 1})
        staged = json.loads((self.tmp / "peeks" / f"replay_{peekreplay.TEST_MAP}.json").read_text())
        self.assertEqual([s["me"]["weapon"] for s in staged], ["weapon_ak47"])

    def test_peek_checks_on_the_reps(self) -> None:
        good = [{"engage": "saw you", "won": True, "head_first": False}]
        self.assertTrue(all(ok for _, ok in peekreplay.test_checks(good)))
        self.assertFalse(any(ok for _, ok in peekreplay.test_checks([{"won": False}])))

    def test_gsi_post_is_the_player_on_the_map(self) -> None:
        s = P._sample(E2E.gsi_post("de_nuke"))
        self.assertEqual((s["map"], s["phase"], s["me"]), ("de_nuke", "live", True))

    def test_clicks_every_half_second(self) -> None:
        self.assertEqual(list(E2E.clicks([], 10.0, 11.0)),
                         [(10.0, "b+", "1"), (10.05, "b-", "1"), (10.5, "b+", "1"), (10.55, "b-", "1")])

    def test_cleanup_removes_only_this_tests_session(self) -> None:
        d = self.tmp / "srv"
        d.mkdir()
        with mock.patch.object(serverdrills, "folder", lambda drill: d if drill == "peeks" else None):
            E2E.cleanup("peeks", "sid")  # no session file: nothing to do
            (d / "session.json").write_text(json.dumps({"id": "other"}))
            E2E.cleanup("peeks", "sid")
            self.assertTrue((d / "session.json").exists())  # someone else's session stays
            E2E.cleanup("peeks", None)
            (d / "session.json").write_text(json.dumps({"id": "sid"}))
            (d / "ready.json").write_text("{}")
            E2E.cleanup("peeks", "sid")
        self.assertEqual(list(d.iterdir()), [])


class SandboxTest(TempTest):
    def test_state_patched_into_the_temp_dir_until_closed(self) -> None:
        real = self.tmp / "tracker.json"
        real.write_text('{"settings": {"start_date": "2026-01-01"}, "sessions": []}')
        box = self.tmp / "box"
        box.mkdir()
        spots = [spot("weapon_ak47", 50)]
        (box / "peeks").mkdir()
        peekreplay.replay_file("de_dust2", box / "peeks").write_text(json.dumps(spots))
        active = P.ACTIVE
        with mock.patch.object(gui_data, "DATA", real), ExitStack() as stack:
            E2E.sandbox(stack, box, {"folder": box / "peeks", "wins_needed": 1}, 7)
            self.assertEqual((P.ACTIVE, gui_data.DATA, ledger.LEDGER, peekserver.MARK),
                             (box / "active.json", box / "tracker.json", box / "ledger.json", box / "peekserver.json"))
            self.assertEqual((box / "tracker.json").read_text(), real.read_text())  # the real plan settings
            self.assertEqual((P._launch({}), P._advance("peeks"), today.minutes_for("peeks")), ("e2e", None, 7))
            self.assertEqual(P._input_logs(0), [box / "inputs.csv.gz"])
            self.assertTrue(cs2ctl.cs2_running())
            # his history, Claude's reviews, the video and his drill demos stay out of it
            self.assertEqual((history.HISTORY, recording.DRILL_DEMOS), (box / "history.jsonl", box / "drill_demos"))
            self.assertEqual((sessionreview.queue({"ended": 999}), recording.start(), recording.stop()), (False, None, None))
            self.assertEqual(peekserver.unit_command("de_dust2")[-len(peekserver.args("de_dust2")) - 3:][:3],
                             peekserver.IDLE)  # idle priority next to his CS2
            self.assertIs(peekserver.stop, E2E.guarded_stop)
            f = serverdrills.write_session("peeks", "de_dust2", "sid", 7, dest=box / "srv")
            body = json.loads(f.read_text())
            self.assertEqual((body["test"], body["wins_needed"], body["spots"]), (True, 1, spots))
        self.assertEqual(P.ACTIVE, active)  # patches end with the stack

    def test_no_real_tracker_no_copy(self) -> None:
        box = self.tmp / "box"
        box.mkdir()
        with mock.patch.object(gui_data, "DATA", self.tmp / "missing.json"), ExitStack() as stack:
            E2E.sandbox(stack, box, {}, 8)
            self.assertFalse((box / "tracker.json").exists())


class GuardTest(TempTest):
    def test_stop_only_while_he_has_no_real_session(self) -> None:
        with mock.patch.object(E2E, "REAL_ACTIVE", self.tmp / "active.json"), \
                mock.patch.object(E2E, "REAL_STOP") as stop:
            E2E.guarded_stop(force=True)
            stop.assert_called_once_with(True)
            (self.tmp / "active.json").write_text("{}")
            E2E.guarded_stop(force=True)
        stop.assert_called_once()  # his server: left alone


class PlayTest(TempTest):
    def setUp(self) -> None:
        super().setUp()
        p = mock.patch.object(E2E, "REAL_ACTIVE", self.tmp / "real_active.json")
        p.start()
        self.addCleanup(p.stop)

    def test_no_server_returns_at_once(self) -> None:
        said: list[str] = []
        a = {"server": None, "map": "de_dust2", "how": "launched"}
        with mock.patch.object(P, "start", return_value=a), mock.patch.object(P, "tick") as tick:
            self.assertIs(E2E.play("peeks", 60, say=said.append), a)
        tick.assert_not_called()
        self.assertEqual(said, ["session None started on de_dust2 (launched)"])

    def test_ticks_until_the_session_is_logged(self) -> None:
        said: list[str] = []
        r1 = {"spot": 0, "result": "won", "head_first": True, "secs": 2.5, "my_hits": 3}
        r2 = {"event": "complete", "cleared": 1}
        active = mock.Mock(exists=mock.Mock(side_effect=[True, True, False]))
        with mock.patch.object(P, "start", return_value={"server": "sid", "map": "de_dust2", "how": "e2e"}), \
                mock.patch.object(P, "ACTIVE", active), mock.patch.object(P, "on_gsi") as gsi, \
                mock.patch.object(P, "tick") as tick, \
                mock.patch.object(serverdrills, "rows", side_effect=[[r1], [r1, r2]]) as rows, \
                mock.patch.object(E2E.time, "sleep") as sleep:
            E2E.play("peeks", 600, say=said.append)
        rows.assert_called_with("peeks", "sid")
        self.assertEqual(gsi.call_args_list, [mock.call(E2E.gsi_post("de_dust2"))] * 2)
        self.assertEqual(tick.call_count, 2)
        self.assertEqual(sleep.call_args_list, [mock.call(E2E.TICK_S)] * 2)
        self.assertEqual(said[1:], ['  {"spot": 0, "result": "won", "head_first": true, "secs": 2.5}',
                                    '  {"event": "complete", "cleared": 1}'])  # each line once

    def test_gives_way_when_he_starts_a_real_drill(self) -> None:
        said: list[str] = []
        E2E.REAL_ACTIVE.write_text("{}")
        with mock.patch.object(P, "start", return_value={"server": "sid", "map": "de_dust2", "how": "e2e"}), \
                mock.patch.object(P, "ACTIVE", mock.Mock(exists=mock.Mock(return_value=True))), \
                mock.patch.object(P, "tick") as tick:
            E2E.play("peeks", 600, say=said.append)
        tick.assert_not_called()
        self.assertEqual(said[-1], "kuhy started a real drill: the test gives way")


class ChecksTest(TempTest):
    def test_a_logged_cleared_session_passes_everything(self) -> None:
        a = {"server": "sid", "date": "2026-12-15"}
        rows = [{"session": "sid", "result": "won", "won": True, "head_first": True, "engage": 0.4},
                {"session": "sid", "event": "complete", "cleared": 1, "spots": 1}]
        (self.tmp / "tracker.json").write_text(json.dumps({"sessions": [
            {"drill": "peeks", "date": "2026-12-15", "value": 100.0, "evidence": {"log": {"ended": "complete"}}}]}))
        (self.tmp / "ledger.json").write_text(json.dumps({"entries": [{"kind": "credit"}]}))
        with mock.patch.object(serverdrills, "rows", return_value=rows):
            demo = self.tmp / "cs2test_peekreplay_1.dem"
            demo.write_bytes(b"x" * (E2E.DEMO_MIN_B + 1))
            out = E2E.checks("peeks", a, self.tmp, True, True, [demo])
        self.assertEqual(len(out), 11)
        self.assertTrue(all(ok for _, ok in out), out)

    def test_nothing_happened_fails(self) -> None:
        with mock.patch.object(serverdrills, "rows") as rows:
            out = E2E.checks("peeks", {}, self.tmp, False, False, [])
        rows.assert_not_called()
        self.assertFalse(any(ok for _, ok in out))


class DemoTest(TempTest):
    def test_own_demos_are_this_runs_test_demos(self) -> None:
        for n in ("cs2test_a_1.dem", "cs2test_a_0.dem", "cs2coach_a_1.dem", "cs2test_a_1.txt"):
            (self.tmp / n).write_bytes(b"x")
        os.utime(self.tmp / "cs2test_a_0.dem", (100, 100))  # an older run's
        with mock.patch.object(recording, "_csgo", return_value=self.tmp):
            self.assertEqual(E2E.own_demos(1000), [self.tmp / "cs2test_a_1.dem"])
        self.assertEqual(E2E.own_demos(1000), [])  # no server installed (conftest: _csgo None)


class LockTest(TempTest):
    def said(self, journal: str) -> str:
        with mock.patch.object(E2E.subprocess, "run", return_value=mock.Mock(stdout=journal)) as run:
            out = E2E.guard_said()
        self.assertIn(E2E.GUARD_UNIT, run.call_args[0][0])
        return out

    def test_guard_said_reads_its_latest_verdict(self) -> None:
        self.assertEqual(self.said(""), "")
        self.assertEqual(self.said("Started Lock\nWARNING not locking yet: owed; no lock until 11:00\n"
                                   "WARNING locking: minutes owed (0/40 min)\nINFO queued behind x\n"),
                         "locking: minutes owed (0/40 min)")

    def refuse(self, said: str, run_s: float = 600) -> str | None:
        with mock.patch.object(E2E, "guard_said", return_value=said):
            return E2E.lock_refusal(run_s, now=datetime(2026, 12, 15, 10, 40))

    def test_lock_refusal(self) -> None:
        self.assertIn("lock is up", self.refuse("locking: minutes owed (0/40 min)"))
        self.assertIn("11:00", self.refuse("not locking yet: owed; no lock until 11:00", 1500))
        self.assertIsNone(self.refuse("not locking yet: owed; no lock until 11:00", 600))
        self.assertIsNone(self.refuse("not locking: practiced and nothing owed"))
        self.assertIsNone(self.refuse(""))

    def test_refusal(self) -> None:
        with mock.patch.object(E2E, "REAL_ACTIVE", self.tmp / "active.json"), \
                mock.patch.object(cs2ctl, "cs2_running", return_value=True), \
                mock.patch.object(E2E, "lock_refusal", return_value="lock") as lock:
            self.assertIsNone(E2E.refusal(60))  # neither his CS2 nor a lock blocks the bot run
            (self.tmp / "active.json").write_text("{}")
            self.assertIn("session is running", E2E.refusal(60))
        lock.assert_not_called()


class MainTest(TempTest):
    def setUp(self) -> None:
        super().setUp()
        self.run = mock.Mock(return_value=mock.Mock(returncode=0))
        for p in [mock.patch.object(E2E.subprocess, "run", self.run),
                  mock.patch.object(E2E, "lock_refusal", return_value=None),
                  mock.patch.object(cs2ctl, "cs2_running", return_value=False),
                  mock.patch.object(P, "ACTIVE", self.tmp / "active.json"),
                  mock.patch.object(E2E, "REAL_ACTIVE", self.tmp / "real_active.json"),
                  mock.patch.object(gui_data, "DATA", self.tmp / "no-tracker.json"),
                  mock.patch.object(serverdrills, "folder", return_value=self.tmp / "srv"),
                  mock.patch.object(peekserver, "running", return_value=False)]:
            p.start()
            self.addCleanup(p.stop)
        src = self.tmp / "src"
        src.mkdir()
        (src / f"replay_{peekreplay.TEST_MAP}.json").write_text(json.dumps([spot("weapon_glock", 10), spot("weapon_ak47", 90)]))
        self.box = self.tmp / "box"
        self.box.mkdir()
        p = mock.patch.object(peekreplay, "replay_file", lambda mp, folder=src: folder / f"replay_{mp}.json")
        p.start()
        self.addCleanup(p.stop)

    def main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(E2E.tempfile, "mkdtemp", return_value=str(self.box)), redirect_stdout(out):
            rc = E2E.main(list(argv))
        return rc, out.getvalue()

    def test_not_while_a_session_runs(self) -> None:
        E2E.REAL_ACTIVE.write_text("{}")
        self.assertEqual(self.main()[0], 2)
        self.run.assert_not_called()

    def test_plugin_build_failure(self) -> None:
        self.run.return_value = mock.Mock(returncode=1)
        rc, out = self.main()
        self.assertEqual((rc, out), (1, "plugin build failed\n"))
        self.assertEqual(self.run.call_args[0][0], [*E2E.BUILD, str(peekserver.INSTALL), "--plugin"])

    def test_failed_run_aborts_stops_and_reports(self) -> None:
        def play(drill: str, timeout: float) -> dict:
            self.assertEqual((drill, timeout), ("peeks", 2 * 60 + 60))
            P.ACTIVE.write_text("{}")  # the session never ended (P.ACTIVE is the sandbox's here)
            demo.write_bytes(b"demo")
            return {"server": "sid", "date": "2026-12-15", "map": "de_dust2"}
        demo = self.tmp / "cs2test_peekreplay_1.dem"
        with mock.patch.object(E2E, "play", play), mock.patch.object(P, "abort") as abort, \
                mock.patch.object(recording, "_csgo", return_value=self.tmp), \
                mock.patch.object(E2E, "REAL_STOP") as stop, \
                mock.patch.object(serverdrills, "rows", return_value=[]):
            rc, out = self.main("--minutes", "2")
        self.assertEqual(rc, 1)
        abort.assert_called_once_with()
        stop.assert_called_once_with(True)
        self.assertIn("FAIL the session ended (no active session left)", out)
        self.assertIn("PASS the coach stopped the server", out)
        self.assertFalse(self.box.exists())  # the temp dir is removed
        self.assertIn("FAIL GOTV recorded the session's demo", out)  # 4 bytes: a header at most
        self.assertFalse(demo.exists())  # and the test demo

    def test_all_checks_pass_keep_the_temp_dir(self) -> None:
        csgo = self.tmp / "csgo"
        csgo.mkdir()
        demo = csgo / "cs2test_peekreplay_1.dem"

        def play(drill: str, timeout: float) -> dict:
            demo.write_bytes(b"demo")  # GOTV during the run
            return {"server": None}
        with mock.patch.object(E2E, "play", play), mock.patch.object(recording, "_csgo", return_value=csgo), \
                mock.patch.object(E2E, "checks", return_value=[("ok", True)]) as checks, \
                mock.patch.object(P, "abort") as abort, mock.patch.object(E2E, "REAL_STOP"):
            rc, out = self.main("--spots", "1", "--keep")
        self.assertEqual((rc, out), (0, "PASS ok\n"))
        abort.assert_not_called()
        self.assertEqual(checks.call_args[0][0], "peeks")
        self.assertEqual(checks.call_args[0][3:], (True, True, [demo]))
        self.assertTrue(demo.exists())  # --keep: the test demo too
        spots = json.loads((self.box / "peeks" / f"replay_{peekreplay.TEST_MAP}.json").read_text())
        self.assertEqual([s["me"]["weapon"] for s in spots], ["weapon_ak47"])  # --spots 1: the rifle


if __name__ == "__main__":
    unittest.main()
