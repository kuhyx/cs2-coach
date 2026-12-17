"""Headless end-to-end test of a server drill (default: replayed peeks): no CS2 client, no player.

    uv run python tools/peekserver/e2e.py [--drill peeks] [--spots 2] [--minutes 8] [--deploy]

It runs the real coach flow: practice.start(drill) boots the dedicated server
(coach.peekserver), the drill's plugin loads the session, then plays it with a
CT bot as me (session.json "test": true). For peeks: the killer's replayed path,
the real fight, death and headshot events, result lines, spots cleared,
"complete". The coach scores those lines, practice.tick() logs the session and
stops the server. The drill's SelfTest (coach.serverdrills) stages its test data
(--spots of it) and adds its own checks.

Faked: only what needs a person. GSI posts (the client on the server's map) and
mouse clicks (the input log). Sandboxed: the coach's state (active session,
tracker, ledger, server mark) lives in a temp dir, so kuhy's records, the lock
and a running coach GUI never see the test. CS2 is not started; his may run (a match):
the server and the plugin build take only idle CPU and disk.

Its own server (coach.testserver, kuhy 2026-12-17: no waiting for his session to end):
cs2-server-test/, a copy of the live server with its own port, unit, session files and
plugin build, so it runs any time, his drill on the live server or not, and the code
under test never reaches his game. --deploy: once every check passed, the drill's plugin
goes to the live server too (install.sh --plugin <Plugin>): a drill he is playing reloads
it and goes on (same session, clock and spot), otherwise his next session has it.

Exit 0 when every check passed; each check printed.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import json
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from coach import cs2ctl, gui_data, history, ledger, peekserver, recording, serverdrills, sessionreview, testserver, today
from coach import practice as P

DRILL = "peeks"
TICK_S = 3.0
RELOAD_TICK_S = 0.25  # until the hot reload: it lands while a rep's marks are up (2.5 s)
BUILD = ["nice", "-n", "19", "ionice", "-c", "3"]  # the plugin build yields to his running CS2


def gsi_post(mp: str) -> dict:
    """What a client on the server's map posts (the player is the provider)."""
    return {"provider": {"steamid": "1"}, "map": {"name": mp, "phase": "live"},
            "player": {"steamid": "1", "activity": "playing", "match_stats": {}, "state": {}}}


def clicks(_paths: list[Path], lo: float, hi: float) -> Iterator[tuple[float, str, str]]:
    """A left click every 50 ms (the drill's shot count and active minutes): a live_shots drill
    (crosshair) counts only shots inside its reps, and a test session's few short reps must
    still hold its min_shots (2 reps of ~2 s at 2 clicks/s never did: the coach never logged it)."""
    t = lo
    while t < hi:
        yield t, "b+", "1"
        yield t + 0.02, "b-", "1"
        t += 0.05


def sandbox(stack: ExitStack, tmp: Path, opts: dict, minutes: float, drill: str | None = None) -> None:
    """The coach's state in `tmp`; only the server and its plugin are real. Sessions are
    test sessions with `opts` (from the drill's SelfTest.stage), on its map (`drill`)."""
    if drill and (sd := serverdrills.DRILLS[drill]).selftest:
        pin = dataclasses.replace(sd, maps=lambda ms, m=sd.selftest.map: [m] if m in ms else [])
        stack.enter_context(mock.patch.dict(serverdrills.DRILLS, {drill: pin}))
    if gui_data.DATA.exists():  # the real plan settings (start date, rotation), copied
        shutil.copy(gui_data.DATA, tmp / "tracker.json")
    (tmp / "hmac.key").write_bytes(b"e2e-test-key")
    write = functools.partial(serverdrills.write_session, test=True, **opts)
    for target, name, value in [
        (P, "DATA", tmp), (P, "ACTIVE", tmp / "active.json"), (P, "SAMPLES", tmp / "active_samples.jsonl"),
        (gui_data, "DATA", tmp / "tracker.json"), (ledger, "LEDGER", tmp / "ledger.json"),
        (ledger, "KEY_FILE", tmp / "hmac.key"), (peekserver, "MARK", tmp / "peekserver.json"),
        (P, "_launch", lambda t: "e2e"), (P, "_advance", lambda after: None),
        (P, "_input_logs", lambda since: [tmp / "inputs.csv.gz"]), (P, "input_events", clicks),
        (cs2ctl, "set_session_cfg", lambda name: None), (cs2ctl, "cs2_running", lambda: True),
        (today, "minutes_for", lambda drill, day=None: minutes), (serverdrills, "write_session", write),
        # his session history, Claude's reviews, the screen video and his drill demos stay his
        (history, "HISTORY", tmp / "history.jsonl"), (sessionreview, "queue", lambda rec: False),
        (recording, "start", lambda: None), (recording, "stop", lambda: None),
        (recording, "DRILL_DEMOS", tmp / "drill_demos"),
        # next to his running CS2 (kuhy, 2026-12-15): the server takes only idle CPU and disk
        (peekserver, "unit_command", functools.partial(peekserver.unit_command, idle=True)),
    ]:
        stack.enter_context(mock.patch.object(target, name, value))


def show(drill: str, r: dict) -> str:
    """A result line, the keys the drill's SelfTest shows."""
    keys = serverdrills.DRILLS[drill].selftest.show  # type: ignore[union-attr]
    return "  " + json.dumps({k: r.get(k) for k in keys if r.get(k) is not None})


def play(drill: str, timeout: float, say=print) -> dict | None:
    """Start the drill, feed GSI, tick the coach till it logs the session (or `timeout`)."""
    a = P.start(drill)
    say(f"session {a['server']} started on {a['map']} ({a['how']})")
    if not a["server"]:
        return a
    end = time.time() + timeout
    seen = 0
    pending = None
    while time.time() < end and P.ACTIVE.exists():
        P.on_gsi(gsi_post(a["map"]))
        P.tick()
        rs = serverdrills.rows(drill, a["server"])
        for r in rs[seen:]:
            say(show(drill, r))
        seen = len(rs)
        pending = hot_reload(drill, a, rs, pending, say)
        time.sleep(TICK_S if pending else RELOAD_TICK_S)
    return a


def _kept(drill: str) -> dict | None:
    """The drill's state.json (DrillCore Keep.cs), or None while missing or half written."""
    try:
        return json.loads((serverdrills.folder(drill) / "state.json").read_text())
    except (OSError, ValueError):
        return None


def hot_reload(drill: str, a: dict, rows: list[dict], pending: tuple[dict, float] | None,
               say=print) -> tuple[dict, float] | None:
    """Once, right after the first rep (its marks still up) and once the plugin kept its tally:
    rewrite the plugin's DLL (CounterStrikeSharp reloads it, as --deploy does mid-session);
    then a["kept"]: the new plugin took back his spot and counts."""
    if "kept" in a:
        return pending
    if pending is None:
        f = serverdrills.folder(drill) / "state.json"
        reps = [r["t"] for r in rows if "result" in r]
        if not reps or not f.exists() or f.stat().st_mtime < reps[-1] or (before := _kept(drill)) is None:
            return None
        p = serverdrills.DRILLS[drill].plugin
        dll = serverdrills.server_root() / "game/csgo/addons/counterstrikesharp/plugins" / p / f"{p}.dll"
        t = time.time()
        dll.write_bytes(dll.read_bytes())
        say("hot reload: the plugin's DLL rewritten mid-session")
        return before, t
    before, t = pending
    f = serverdrills.folder(drill) / "state.json"
    if f.exists() and f.stat().st_mtime > t and (now := _kept(drill)) is not None:
        a["kept"] = now == before
        say(f"hot reload: {'kept' if a['kept'] else 'LOST'} his spot and counts")
    return pending


def metric(drill: str) -> str:
    """The drill's metric in drills/drills.json (what the coach logs)."""
    return next(d["metric"] for d in json.loads(gui_data.DRILLS.read_text())["drills"] if d["id"] == drill)


def own_demos(since: float) -> list[Path]:
    """The GOTV demos a test session wrote (cs2test_*.dem, the coach leaves them) since `since`."""
    csgo = recording._csgo()
    return sorted(f for f in csgo.glob("cs2test_*.dem") if f.stat().st_mtime >= since) if csgo else []


def checks(drill: str, a: dict, tmp: Path, ended: bool, stopped: bool, demos: list[Path]) -> list[tuple[str, bool]]:
    """What a finished, logged session must show (`ended`, `stopped`, `demos`: taken before the cleanup)."""
    sd = serverdrills.DRILLS[drill]
    rs = serverdrills.rows(drill, a["server"]) if a.get("server") else []
    reps = [r for r in rs if "result" in r]
    tracker = json.loads((tmp / "tracker.json").read_text()) if (tmp / "tracker.json").exists() else {}
    logged = [s for s in tracker.get("sessions", []) if s.get("drill") == drill and s.get("date") == a["date"]
              and (s.get("evidence") or {}).get("log", {}).get("ended") is not None]
    credit = ledger._read(tmp / "ledger.json")
    g = sd.score(rs)
    return [
        ("the server came up and the plugin loaded the session", bool(a.get("server"))),
        ("reps ran and wrote result lines", bool(reps)),
        ("a hot reload mid-session kept his spot and counts", a.get("kept") is True),
        *sd.selftest.checks(reps),  # type: ignore[union-attr]
        ("all spots cleared: the plugin says complete", g["complete"]),
        ("the coach logged the session (verified, scored)", bool(logged) and logged[-1]["value"] == g[metric(drill)]),
        ("the lock got signed minutes", bool(credit)),
        ("the session ended (no active session left)", ended),
        ("the coach stopped the server", stopped),
        ("GOTV recorded the session's demo", any(f.stat().st_size > DEMO_MIN_B for f in demos)),
        ("the demo can be read (demoparser2)", bool(demos) and all(demo_reads(f) for f in demos)),
    ]


def demo_reads(demo: Path) -> bool:
    """demoparser2 gets through the demo's entities (the spray drill's beams once made every
    read fail with EntityNotFound: coach.sessionreview could not use the demo)."""
    from demoparser2 import DemoParser
    try:
        DemoParser(str(demo)).parse_event("weapon_fire")
    except KeyboardInterrupt:
        raise
    except BaseException:  # noqa: BLE001  (its own untyped errors; a Rust panic is a BaseException)
        return False
    return True


def cleanup(drill: str, sid: str | None) -> None:
    """The plugin's session file of this test, if still the current one."""
    d = serverdrills.folder(drill)
    try:
        if sid and json.loads((d / "session.json").read_text()).get("id") == sid:
            (d / "session.json").unlink()
            (d / "ready.json").unlink(missing_ok=True)
    except (OSError, json.JSONDecodeError):
        pass


GUARD_UNIT = "cs2-guard.service"
DEMO_MIN_B = 1024   # a demo with frames in it, not just a header


def guard_said() -> str:
    """The CS2 guard's latest verdict today, level word dropped ('' if none)."""
    out = subprocess.run(["journalctl", "--user", "-u", GUARD_UNIT, "--since", "today", "--no-pager", "-o", "cat"],
                         check=False, capture_output=True, text=True).stdout
    said = [ln for ln in out.splitlines() if "locking" in ln]
    return re.sub(r"^(DEBUG|INFO|WARNING|ERROR)\s+", "", said[-1]) if said else ""


def lock_refusal(run_s: float, now: datetime | None = None) -> str | None:
    """No test while the CS2 lock is up or may come inside the run (CLAUDE.md)."""
    said = guard_said()
    if said.startswith("locking:"):
        return f"the CS2 lock is up ({said}): not now"
    if (m := re.search(r"no lock until (\d{1,2}):(\d{2})", said)):
        now = now or datetime.now()
        at = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
        if (at - now).total_seconds() < run_s:
            return f"the CS2 lock may come at {m[1]}:{m[2]}, inside the run: not now"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--drill", default=DRILL, choices=[k for k, v in serverdrills.DRILLS.items() if v.selftest])
    ap.add_argument("--spots", type=int, default=2, help="how much test data the drill stages (peeks: spots)")
    ap.add_argument("--minutes", type=float, default=8)
    ap.add_argument("--keep", action="store_true", help="keep the temp dir and the test demo")
    ap.add_argument("--deploy", action="store_true", help="all passed: the drill's plugin to the live server too")
    args = ap.parse_args(argv)
    for sig in (signal.SIGINT, signal.SIGTERM):  # clean stop, in background too
        signal.signal(sig, signal.default_int_handler)
    if not testserver.sync():
        return 1
    plugin = serverdrills.DRILLS[args.drill].plugin
    if not testserver.build(BUILD, plugin):
        print("plugin build failed")
        return 1
    with ExitStack() as tree:  # the test server, from the session to the cleanup
        for target, name, value in testserver.patches():
            tree.enter_context(mock.patch.object(target, name, value))
        results = run(args)
    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    if not all(ok for _, ok in results):
        return 1
    if args.deploy:
        if not testserver.build(BUILD, plugin, live=True):
            print(f"deploy failed: the live server keeps its {plugin}")
            return 1
        print(f"deployed: the live server has this {plugin} (a drill he is playing reloads it)")
    return 0


def run(args: argparse.Namespace) -> list[tuple[str, bool]]:
    """The test server session, its checks, the cleanup."""
    tmp = Path(tempfile.mkdtemp(prefix="cs2coach-e2e-"))
    a: dict | None = None
    results: list[tuple[str, bool]] = []
    try:
        opts = serverdrills.DRILLS[args.drill].selftest.stage(tmp, args.spots)  # type: ignore[union-attr]
        with ExitStack() as stack:
            sandbox(stack, tmp, opts, args.minutes, args.drill)
            ended = stopped = False
            since = time.time() - 1
            try:
                a = play(args.drill, args.minutes * 60 + 60)
                ended, stopped = not P.ACTIVE.exists(), not peekserver.running()
            finally:
                if P.ACTIVE.exists():
                    P.abort()
                peekserver.stop(force=True)
            demos = own_demos(since)
            results = checks(args.drill, a or {}, tmp, ended, stopped, demos)
            for f in demos if not args.keep else []:
                f.unlink(missing_ok=True)
    finally:
        cleanup(args.drill, (a or {}).get("server"))
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    return results


if __name__ == "__main__":
    sys.exit(main())
