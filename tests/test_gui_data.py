"""coach.gui_data: tracker I/O, the state snapshot, health checks and tracker edits.

All paths go to a temp dir; practice, systemctl and Steam are faked.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from coach import gui_data as G
from coach.report import INPUT_TARGETS, TARGETS

PLAN = {"start_date": "2026-12-15", "cycle_weeks": [{"name": "Drill week"}], "drills": []}


class Base(unittest.TestCase):
    def setUp(self) -> None:
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.tmp = Path(td.name)
        (self.tmp / "drills.json").write_text(json.dumps(PLAN))
        self.data = self.tmp / "data" / "tracker.json"
        for name, val in [("DRILLS", self.tmp / "drills.json"), ("DATA", self.data),
                          ("INPUT_REPORTS", self.tmp / "inputs"), ("MATCHES", self.tmp / "matches"),
                          ("DEMOS", self.tmp / "demos")]:
            self.patch(G, name, val)
        self.live = self.patch(G.practice, "live", return_value=None)

    def patch(self, target: object, name: str, value: object = mock.DEFAULT, **kw: object) -> mock.MagicMock:
        p = mock.patch.object(target, name, value, **kw)
        m = p.start()
        self.addCleanup(p.stop)
        return m

    def write(self, folder: str, name: str, obj: object, mtime: float) -> None:
        d = self.tmp / folder
        d.mkdir(exist_ok=True)
        f = d / name
        f.write_text(obj if isinstance(obj, str) else json.dumps(obj))
        os.utime(f, (mtime, mtime))

    def tracker(self) -> dict:
        return json.loads(self.data.read_text())


class GuiDataTest(Base):
    def test_load_and_save_tracker(self) -> None:
        self.assertEqual(G.load_tracker(), {"sessions": [], "ratings": [], "settings": {}})
        G.save_tracker({"sessions": [{"drill": "a"}], "x": 1})
        self.assertFalse(self.data.with_suffix(".tmp").exists())
        self.assertEqual(G.load_tracker(), {"sessions": [{"drill": "a"}], "x": 1, "ratings": [], "settings": {}})

    def test_plan_start_date_setting_overrides(self) -> None:
        self.assertEqual(G.plan(), PLAN)
        G.save_tracker({"settings": {"start_date": "2027-01-04"}})
        self.assertEqual(G.plan()["start_date"], "2027-01-04")
        G.save_tracker({"settings": {"week_drills_h": {"2026-12-15": 9}}})
        self.assertEqual(G.plan()["week_drills_h"], {"2026-12-15": 9})

    def test_state_without_reports(self) -> None:
        s = G.state()
        self.assertEqual((s["plan"], s["sessions"], s["ratings"], s["matches"], s["inputs"]), (PLAN, [], [], [], []))
        self.assertIsNone(s["active"])
        self.assertEqual(s["today"], date.today().isoformat())
        k = next(iter(TARGETS))
        self.assertEqual(s["targets"]["match"][k],
                         {"target": TARGETS[k][0], "higher": TARGETS[k][1], "label": TARGETS[k][2]})
        self.assertEqual(set(s["targets"]["input"]), set(INPUT_TARGETS))

    def test_state_snapshot(self) -> None:
        G.save_tracker({"sessions": [{"drill": "b", "date": "2026-12-16"}, {"drill": "a", "date": "2026-12-15"}],
                        "ratings": [{"date": "2026-12-15", "rating": 12000}]})
        ts = time.mktime(date(2026, 12, 15).timetuple()) + 3600
        self.write("matches", "m2.json", {"kills": 20}, ts + 86400)
        self.write("matches", "m1.json", {"kills": 10, "flagged_rounds": [{"tick": 5}]}, ts)
        self.write("matches", "broken.json", "{nope", ts)
        self.write("inputs", "i1.json", {"counter_strafe": 0.8}, ts)
        self.live.return_value = {"drill": "a"}
        s = G.state()
        self.assertEqual([(x["drill"], x["_i"]) for x in s["sessions"]], [("a", 1), ("b", 0)])
        self.assertEqual(s["ratings"], [{"date": "2026-12-15", "rating": 12000, "_i": 0}])
        self.assertEqual([(m["_id"], m["kills"], m["_date"]) for m in s["matches"]],
                         [("m1", 10, "2026-12-15"), ("m2", 20, "2026-12-16")])
        self.assertEqual([(i["_id"], i["_date"]) for i in s["inputs"]], [("i1", "2026-12-15")])
        self.assertEqual(s["matches"][0]["flagged_rounds"], [{"tick": 5, "guide": None, "clip": None, "clip_status": "The match demo is not on disk, so this view cannot be recorded."}])  # coach.roundguide, coach.roundclips
        self.assertEqual(s["active"], {"drill": "a"})
        # Analyzed later, played earlier: dated (and ordered) by the demo.
        (self.tmp / "demos").mkdir()
        dem = self.tmp / "demos" / "m2.dem"
        dem.touch()
        os.utime(dem, (ts - 86400, ts - 86400))
        self.assertEqual([(m["_id"], m["_date"]) for m in G.state()["matches"]],
                         [("m2", "2026-12-14"), ("m1", "2026-12-15")])

    def test_unit_active(self) -> None:
        run = self.patch(G.subprocess, "run")
        run.return_value = subprocess.CompletedProcess([], 0, "active\n", "")
        self.assertTrue(G._unit_active("x.service"))
        run.assert_called_once_with(["systemctl", "--user", "is-active", "x.service"],
                                    capture_output=True, text=True, timeout=3)
        run.return_value = subprocess.CompletedProcess([], 3, "inactive\n", "")
        self.assertFalse(G._unit_active("x.service"))
        run.side_effect = OSError("no systemctl")
        self.assertFalse(G._unit_active("x.service"))
        run.side_effect = subprocess.TimeoutExpired("systemctl", 3)
        self.assertFalse(G._unit_active("x.service"))

    def lib(self, name: str, manifest: str | None) -> Path:
        lib = self.tmp / name
        (lib / "steamapps").mkdir(parents=True)
        if manifest is not None:
            (lib / "steamapps" / "appmanifest_730.acf").write_text(manifest)
        return lib

    def test_cs2_install(self) -> None:
        libs = self.patch(G, "library_folders", return_value=[])
        self.assertEqual(G._cs2_install(), {"present": False, "ready": False, "pct": 0.0})
        empty = self.lib("empty", None)
        ready = self.lib("ready", '"StateFlags"\t\t"4"\n"BytesToDownload"\t\t"100"')
        libs.return_value = [empty, ready]
        self.assertEqual(G._cs2_install(), {"present": True, "ready": True, "pct": 100.0})
        part = self.lib("part", '"StateFlags" "1026"\n"BytesToDownload" "1000"\n"BytesDownloaded" "250"')
        libs.return_value = [part]
        self.assertEqual(G._cs2_install(), {"present": True, "ready": False, "pct": 25.0})
        nototal = self.lib("nototal", '"StateFlags" "2"')
        libs.return_value = [nototal]
        self.assertEqual(G._cs2_install(), {"present": True, "ready": False, "pct": 0.0})

    def test_cs2_install_measures_staging_dir(self) -> None:
        lib = self.lib("stage", '"StateFlags" "1026"\n"BytesToDownload" "100"\n"BytesDownloaded" "0"')
        staging = lib / "steamapps" / "downloading" / "730" / "sub"
        staging.mkdir(parents=True)
        with open(staging / "chunk", "wb") as f:
            f.write(b"x" * 8192)
            os.fsync(f.fileno())  # allocate the blocks now (delayed allocation would report 0)
        self.patch(G, "library_folders", return_value=[lib])
        # Disk blocks of the staged files are counted; the bar never reaches 100 before Steam says ready.
        self.assertEqual(G._cs2_install(), {"present": True, "ready": False, "pct": 99.9})

    def test_health(self) -> None:
        self.patch(G, "_cs2_install", return_value={"present": False})
        active = self.patch(G, "_unit_active", side_effect=lambda u: u.endswith(".path"))
        h = G.health()
        self.assertEqual((h["cs2"], h["demos"], h["last_match"]), ({"present": False}, 0, None))
        self.assertEqual(h["units"], {"cs2-coach-inputrec.service": False, "cs2-coach-ingest.path": True,
                                      "cs2-coach-report.timer": False})
        self.assertEqual(active.call_count, 3)
        (self.tmp / "matches").mkdir()
        self.assertIsNone(G.health()["last_match"])
        self.write("matches", "a.json", {}, 1000.0)
        self.write("matches", "b.json", {}, 2000.0)
        (self.tmp / "demos").mkdir()
        (self.tmp / "demos" / "x.dem").write_bytes(b"")
        (self.tmp / "demos" / "x.txt").write_bytes(b"")
        h = G.health()
        self.assertEqual((h["last_match"], h["demos"]), (2000.0, 1))
        self.assertIsInstance(h["now"], float)
        self.assertEqual(h["steam"]["token"], "missing")  # the GUI offers 'Connect Steam for match demos'
        self.assertEqual(h["steam"]["login"], {"state": "idle"})

    def test_agent_releases(self) -> None:
        log = self.tmp / "agent_releases.jsonl"
        self.patch(G, "RELEASES", log)
        self.assertEqual(G.agent_releases(), {"active": False, "recent": []})
        rows = [{"event": "end", "text": "a"}, {"event": "refused", "text": "b"}, {"event": "start", "text": "c"}]
        log.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
        self.assertEqual(G.agent_releases(2), {"active": True, "recent": [rows[2]]})  # a bad line is skipped
        self.assertEqual(G.health()["releases"], {"active": True, "recent": rows})
        log.write_text("\n".join(json.dumps(r) for r in rows[:2]))
        self.assertEqual(G.agent_releases(), {"active": False, "recent": rows[:2]})


class ApplyTest(Base):
    def test_session_actions_go_to_practice(self) -> None:
        start = self.patch(G.practice, "start")
        finish = self.patch(G.practice, "finish")
        abort = self.patch(G.practice, "abort")
        G.apply("start", {"drill": "aim_botz"})
        G.apply("start", {})
        self.assertEqual(start.call_args_list, [mock.call("aim_botz", None), mock.call("", None)])
        for v in (None, ""):
            G.apply("finish", {"value": v})
        G.apply("finish", {})
        G.apply("finish", {"value": "42.5"})
        self.assertEqual(finish.call_args_list, [mock.call(None)] * 3 + [mock.call(42.5)])
        with self.assertRaisesRegex(G.BadRequest, "range"):
            G.apply("finish", {"value": 2e6})
        G.apply("abort", {})
        abort.assert_called_once_with()
        login = self.patch(G.steamlogin, "start_login")
        G.apply("steam_login", {})
        G.apply("steam_login", {"account": "kuhy", "password": "pw"})
        self.assertEqual(login.call_args_list, [mock.call("", ""), mock.call("kuhy", "pw")])
        code = self.patch(G.steamlogin, "submit_code", return_value=True)
        G.apply("steam_code", {"code": "ab12c"})
        code.return_value = False
        with self.assertRaisesRegex(G.BadRequest, "no login waits"):
            G.apply("steam_code", {})
        self.assertEqual(code.call_args_list, [mock.call("ab12c"), mock.call("")])
        cancel = self.patch(G.steamlogin, "cancel")
        G.apply("steam_cancel", {})
        cancel.assert_called_once_with()
        self.assertFalse(self.data.exists())

    def test_rating(self) -> None:
        G.apply("rating", {"date": "2026-12-16", "rating": "15000.7"})
        G.apply("rating", {"date": "2026-12-14", "rating": 14000})
        G.apply("rating", {"rating": 0})
        today = date.today().isoformat()
        self.assertEqual(self.tracker()["ratings"], sorted([
            {"date": "2026-12-14", "rating": 14000}, {"date": "2026-12-16", "rating": 15000},
            {"date": today, "rating": 0}], key=lambda r: r["date"]))
        for body, err in [({"date": "16.12.2026", "rating": 1}, "date"), ({"rating": None}, "value"),
                          ({"rating": "lots"}, "value"), ({"rating": 40001}, "range"), ({"rating": -1}, "range")]:
            with self.subTest(body=body), self.assertRaisesRegex(G.BadRequest, f"^{err}$"):
                G.apply("rating", body)
        self.assertEqual(len(self.tracker()["ratings"]), 3)

    def test_delete(self) -> None:
        G.save_tracker({"sessions": [{"drill": "a"}, {"drill": "b"}], "ratings": [{"rating": 1}]})
        G.apply("delete", {"kind": "session", "index": 0})
        G.apply("delete", {"kind": "rating", "index": "0"})
        t = self.tracker()
        self.assertEqual((t["sessions"], t["ratings"]), ([{"drill": "b"}], []))
        for body, err in [({"kind": "match", "index": 0}, "kind"), ({"index": 0}, "kind"),
                          ({"kind": "rating", "index": 0}, "index"), ({"kind": "session", "index": 1}, "range"),
                          ({"kind": "session", "index": -1}, "range"), ({"kind": "session"}, "value")]:
            with self.subTest(body=body), self.assertRaisesRegex(G.BadRequest, f"^{err}$"):
                G.apply("delete", body)
        self.assertEqual(self.tracker()["sessions"], [{"drill": "b"}])

    def test_settings(self) -> None:
        G.apply("settings", {})
        self.assertEqual(self.tracker()["settings"], {})
        G.apply("settings", {"start_date": "2027-01-04"})
        self.assertEqual(self.tracker()["settings"], {"start_date": "2027-01-04"})
        G.apply("settings", {"start_date": ""})
        self.assertEqual(self.tracker()["settings"]["start_date"], date.today().isoformat())
        with self.assertRaisesRegex(G.BadRequest, "date"):
            G.apply("settings", {"start_date": "soon"})
        G.apply("settings", {"week": "2026-12-15", "week_drills_h": 9})  # his hours for the week
        self.assertEqual(self.tracker()["settings"]["week_drills_h"],
                         {"2026-12-15": {"h": 9.0, "from": date.today().isoformat()}})
        G.apply("settings", {"week": "2026-12-15", "week_drills_h": None})  # back to the plan's
        self.assertEqual(self.tracker()["settings"]["week_drills_h"], {})
        with self.assertRaisesRegex(G.BadRequest, "range"):
            G.apply("settings", {"week": "2026-12-15", "week_drills_h": 0})

    def test_ingest_and_unknown(self) -> None:
        popen = self.patch(G.subprocess, "Popen")
        G.apply("ingest", {})
        popen.assert_called_once_with(["systemctl", "--user", "start", "--no-block", "cs2-coach-ingest.service"])
        with self.assertRaises(KeyError):
            G.apply("bogus", {})
        self.assertFalse(self.data.exists())



def test_suggestion_pick_goes_to_sessionreview() -> None:
    with mock.patch.object(G.sessionreview, "decide") as decide:
        G.apply("suggestion", {"id": "1-0", "choice": "change", "note": "less time"})
        G.apply("suggestion", {"id": "1-0", "choice": "skip"})
    assert [c.args for c in decide.call_args_list] == [("1-0", "change", "less time"), ("1-0", "skip", "")]
    with mock.patch.object(G.sessionreview, "decide", side_effect=ValueError("choice")):
        try:
            G.apply("suggestion", {})
        except G.BadRequest as e:
            assert str(e) == "choice"
        else:
            raise AssertionError("no BadRequest")


if __name__ == "__main__":
    unittest.main()
