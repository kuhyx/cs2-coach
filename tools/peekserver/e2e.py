"""Headless end-to-end test of a server drill (default: replayed peeks): no CS2 client, no player.

    .venv/bin/python tools/peekserver/e2e.py [--drill peeks] [--spots 2] [--minutes N] [--more-maps] [--deploy]

It runs the real coach flow: practice.start(drill) boots the dedicated server
(coach.peekserver), the drill's plugin loads the session, then plays it with a
CT bot as me (session.json "test": true). For peeks: the killer's replayed path,
the real fight, death and headshot events, result lines, spots cleared, and the end
(SelfTest.end: "complete", peeks and trade "timeup" after their later laps; with --more-maps, "complete" after its
first: another map is left, coach.refill). The coach scores those lines,
practice.tick() logs the session and stops the server. The drill's SelfTest (coach.serverdrills) stages its test data
(--spots of it) and adds its own checks.

Faked: only what needs a person. GSI posts (the client on the server's map) and
mouse clicks (the input log). Sandboxed: the coach's state (active session,
tracker, ledger, server mark) lives in a temp dir, so kuhy's records, the lock
and a running coach GUI never see the test. CS2 is not started; his may run (a match):
then the server and the build take only idle CPU and disk, else the server its fair share.

Its own server (coach.testserver, kuhy 2026-12-17: no waiting for his session): a free
slot's cs2-server-test<n>/, a copy of the live server with its own port, unit, session files
and plugin build: it runs any time, beside other e2e runs, and untested code never reaches
his game. --deploy: all passed, the plugin goes live too (install.sh --plugin <Plugin>): a
drill he plays reloads it and goes on (same session, clock, spot), else his next session has it.

Exit 0 when every check passed; each check printed.
"""
from __future__ import annotations

import argparse
import dataclasses
import functools
import importlib.util
import json
import os
import shutil
import signal
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from coach import (
    aborting,
    chatprobe,
    cs2ctl,
    e2ephases as ph,
    earlycs2,
    e2eslot,
    gui_data,
    history,
    leadin,
    ledger,
    lockdays,
    peekserver,
    recording,
    refill,
    rejoin,
    serverdrills,
    sessionreview,
    testserver,
    today,
    wtdata,
)
from coach import practice as P

_CSPEC = importlib.util.spec_from_file_location("peekserver_e2e_checks", Path(__file__).with_name("e2e_checks.py"))
_C = importlib.util.module_from_spec(_CSPEC)
_CSPEC.loader.exec_module(_C)  # type: ignore[union-attr]
checks, own_demos, metric, guard_said, lock_refusal = _C.checks, _C.own_demos, _C.metric, _C.guard_said, _C.lock_refusal
GUARD_UNIT, DEMO_MIN_B = _C.GUARD_UNIT, _C.DEMO_MIN_B
_RSPEC = importlib.util.spec_from_file_location("peekserver_reload", Path(__file__).with_name("reload.py"))
_R = importlib.util.module_from_spec(_RSPEC)
_RSPEC.loader.exec_module(_R)  # type: ignore[union-attr]
hot_reload, settle = _R.hot_reload, _R.settle  # the mid-session hot reload and its "kept" (reload.py)

DRILL = "peeks"
TICK_S = 0.5
RELOAD_TICK_S = 0.25  # until the hot reload (a rep's marks are up 2.5 s)
SLACK_S = 180  # the run's timeout past the coach's minutes: the boot, and a plugin clock past them (peeks)
STRETCH_MAX = 4.0  # an overloaded box runs the game slower than the clock: 92 s of play in 195 s at load 80


def run_timeout(minutes: float) -> float:
    """The run's wall-clock cap, longer by the load per core (up to STRETCH_MAX times)."""
    per_core = os.getloadavg()[0] / (os.cpu_count() or 1)
    return (minutes * 60 + SLACK_S) * min(STRETCH_MAX, max(1.0, per_core))


BUILD = ["nice", "-n", "19", "ionice", "-c", "3"]  # the plugin build yields to his running CS2


def gsi_post(mp: str) -> dict:
    """What a client on the server's map posts (the player is the provider)."""
    return {"provider": {"steamid": "1"}, "map": {"name": mp, "phase": "live"},
            "player": {"steamid": "1", "activity": "playing", "match_stats": {}, "state": {}}}


def clicks(_paths: list[Path], lo: float, hi: float) -> Iterator[tuple[float, str, str]]:
    """A left click every 50 ms (the drill's shot count and active minutes): a live_shots drill
    counts only shots inside its reps, and a test session's few short reps must hold its min_shots."""
    t = lo
    while t < hi:
        yield t, "b+", "1"
        yield t + 0.02, "b-", "1"
        t += 0.05


def complete_when_ended(done, a: dict, ev: dict) -> bool:
    """P._complete in a test: it logs only once the plugin ended the session (its end row), not on
    the coach's few test minutes. A "timeup" ends the session on the plugin's clock, which in a test
    is game time (Played.cs: timescale 4 for nades, 6 for peeks) and so runs out minutes before the
    coach's wall-clock minutes do; the coach used to wait out the rest (289 s with a failing nades run,
    437 s with trade). Now the minutes the coach counted are the session's minutes, as the plugin
    ended it. Its checks are the same: the end event is still judged and everything else is logged."""
    if (ended := (ev.get("log") or {}).get("ended")) is None:
        return False
    if ended == "timeup" and 0 < ev["active_min"] < ev["need_min"]:
        a["minutes"] = ev["active_min"]
        P._save_active(a)
        ev = P.evidence(a)
    return done(a, ev)


def sandbox(stack: ExitStack, tmp: Path, opts: dict, minutes: float, drill: str | None = None) -> None:
    """The coach's state in `tmp`; only the server and its plugin are real. Sessions are
    test sessions with `opts` (from the drill's SelfTest.stage), on its map (`drill`)."""
    if drill and (sd := serverdrills.DRILLS[drill]).selftest:
        pin = dataclasses.replace(sd, maps=lambda ms, m=sd.selftest.map: [m] if m in ms else [])
        stack.enter_context(mock.patch.dict(serverdrills.DRILLS, {drill: pin}))
        if plan := _C.off_plan(tmp, drill):  # spray: on its server again (e2e_checks.OFF_PLAN)
            stack.enter_context(mock.patch.object(gui_data, "DRILLS", plan))
    if gui_data.DATA.exists():  # the real plan settings (start date, rotation), copied
        shutil.copy(gui_data.DATA, tmp / "tracker.json")
    (tmp / "hmac.key").write_bytes(b"e2e-test-key")
    write = functools.partial(serverdrills.write_session, test=True, **opts)
    his_cs2 = cs2ctl.cs2_running()  # before the sandbox says it runs
    for target, name, value in [
        (P, "DATA", tmp), (P, "ACTIVE", tmp / "active.json"), (P, "SAMPLES", tmp / "active_samples.jsonl"),
        (gui_data, "DATA", tmp / "tracker.json"), (ledger, "LEDGER", tmp / "ledger.json"),
        (ledger, "KEY_FILE", tmp / "hmac.key"), (peekserver, "MARK", tmp / "peekserver.json"),
        (P, "_complete", functools.partial(complete_when_ended, P._complete)),
        (P, "_launch", lambda t: "e2e"), (P, "_advance", lambda after: None),
        (P, "_input_logs", lambda since: [tmp / "inputs.csv.gz"]), (P, "input_events", clicks),
        (cs2ctl, "set_session_cfg", lambda name: None), (cs2ctl, "cs2_running", lambda: True),
        (today, "minutes_for", lambda drill, day=None: minutes), (serverdrills, "write_session", write),
        (leadin, "_played", lambda drill, day: True),  # the drill under test, not its lead-in (flow)
        (lockdays, "owed", lambda: None),  # his real lock says a paid day starts no drill (coach.catchup)
        (rejoin, "stop_joins", lambda: None), (aborting, "STAMP", tmp / "aborted"),  # nor stop his own drill's start
        (earlycs2, "FILE", tmp / "early_cs2"),
        # his history, Claude's reviews, screen video and drill demos stay his
        (history, "HISTORY", tmp / "history.jsonl"), (sessionreview, "queue", lambda rec: False),
        (recording, "start", lambda a=None: None), (recording, "stop", lambda: None),
        (recording, "DRILL_DEMOS", tmp / "drill_demos"),
        # next to his running CS2 (kuhy, 2026-12-15) the server takes only idle CPU and disk; else its fair
        # share, so other work can't starve it (kuhy, 2026-12-18: "make it so it is fast even under heavy load")
        (peekserver, "unit_command", functools.partial(peekserver.unit_command, idle=his_cs2)),
    ]:
        stack.enter_context(mock.patch.object(target, name, value))


def show(drill: str, r: dict) -> str:
    """A result line (the SelfTest's show keys)."""
    keys = serverdrills.DRILLS[drill].selftest.show  # type: ignore[union-attr]
    return "  " + json.dumps({k: r.get(k) for k in keys if r.get(k) is not None})


def play(drill: str, timeout: float, say=print, tmp: Path | None = None) -> dict | None:
    """Start the drill, feed GSI, tick the coach till it logs the session (or `timeout`). With `tmp`, the
    bot also writes in chat while it plays (coach.chatprobe)."""
    a = P.start(drill)
    say(f"session {a['server']} started on {a['map']} ({a['how']})")
    ph.mark("boot")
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
        if tmp:
            chatprobe.step(drill, a, tmp, say)
        pending = hot_reload(drill, a, rs, pending, say)
        time.sleep(TICK_S if pending else RELOAD_TICK_S)
    if pending is not None:
        settle(drill, a, rs, pending, say)
    ph.mark("play")
    return a


def cleanup(drill: str, sid: str | None) -> None:
    """The plugin's session file of this test, if still current."""
    d = serverdrills.folder(drill)
    try:
        if sid and json.loads((d / "session.json").read_text()).get("id") == sid:
            (d / "session.json").unlink()
            (d / "ready.json").unlink(missing_ok=True)
    except (OSError, json.JSONDecodeError):
        pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--drill", default=DRILL, choices=[k for k, v in serverdrills.DRILLS.items() if v.selftest])
    ap.add_argument("--spots", type=int, default=2, help="how much test data the drill stages (peeks: spots)")
    ap.add_argument("--minutes", type=float, default=None, help="the session's (default: the drill's SelfTest.minutes)")
    ap.add_argument("--keep", action="store_true", help="keep the temp dir and the test demo")
    ap.add_argument("--more-maps", action="store_true",
                    help="peeks: another map is left (coach.refill), so lap 1 cleared ends it complete")
    ap.add_argument("--deploy", action="store_true", help="all passed: the drill's plugin to the live server too")
    args = ap.parse_args(argv)
    if args.more_maps and args.drill != "peeks":
        ap.error("--more-maps is for peeks")
    for sig in (signal.SIGINT, signal.SIGTERM):  # clean stop, in background too
        signal.signal(sig, signal.default_int_handler)
    wtdata.ensure()  # a worktree's data/ (not in git) from the main checkout: its SelfTest stages from it
    ph.start()
    with testserver.claimed() as slot:  # a test server of its own
        ph.mark("slot")
        return claimed(args, slot)


def claimed(args: argparse.Namespace, slot: testserver.Slot) -> int:
    """main, the slot's test server ours."""
    if not testserver.sync(slot=slot):
        return 1
    ph.mark("sync")
    plugin = serverdrills.DRILLS[args.drill].plugin
    chatprobe.freshen(slot, plugin)
    if not testserver.build(BUILD, plugin, slot=slot):
        print("plugin build failed")
        return 1
    ph.mark("build")
    with ExitStack() as tree:  # the test server, from the session to the cleanup
        for target, name, value in testserver.patches(slot):
            tree.enter_context(mock.patch.object(target, name, value))
        results = run(args)
    sys.stdout.flush()  # the rows printed so far first: the phases line was glued onto the last one
    print(ph.report(), file=sys.stderr)  # not stdout: the checks' lines
    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    if not all(ok for _, ok in results):
        return 1
    if args.deploy:
        if not testserver.build(BUILD, plugin, live=True, slot=slot):
            print(f"deploy failed: the live server keeps its {plugin}")
            return 1
        print(f"deployed: the live server has this {plugin} (a drill he is playing reloads it)")
    return 0


def run(args: argparse.Namespace) -> list[tuple[str, bool]]:
    """The test server session, checks, cleanup."""
    st = serverdrills.DRILLS[args.drill].selftest
    minutes = args.minutes or st.minutes  # type: ignore[union-attr]
    tmp = Path(tempfile.mkdtemp(prefix="cs2coach-e2e-"))
    a: dict | None = None
    results: list[tuple[str, bool]] = []
    try:
        opts = serverdrills.DRILLS[args.drill].selftest.stage(tmp, args.spots)  # type: ignore[union-attr]
        with ExitStack() as stack:
            sandbox(stack, tmp, opts, minutes, args.drill)
            if args.more_maps:  # the sandbox has its one map only: say another one is left
                stack.enter_context(mock.patch.object(refill, "more", lambda d, mp, day: True))
            ended = stopped = False
            since = time.time() - 1
            try:
                a = play(args.drill, run_timeout(minutes), tmp=tmp)
                ended, stopped = not P.ACTIVE.exists(), not peekserver.running()
            finally:
                if P.ACTIVE.exists():
                    P.abort()
                peekserver.stop(force=True)
                ph.mark("stop")
            demos = own_demos(since)
            results = checks(args.drill, a or {}, tmp, ended, stopped, demos, args.more_maps)
            results += chatprobe.checks(args.drill, a or {})
            for f in demos if not args.keep else []:
                f.unlink(missing_ok=True)
            ph.mark("checks")
    finally:
        cleanup(args.drill, (a or {}).get("server"))
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    return results


if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main())   # no build slot held for a wait
