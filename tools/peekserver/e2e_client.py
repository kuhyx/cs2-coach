"""Live end-to-end test of a server drill (default: replayed peeks) with the real CS2 client and a mock coach.

    .venv/bin/python tools/peekserver/e2e_client.py [--drill peeks] [--minutes 3] [--spots 2]

Like e2e.py, the coach's state (active session, tracker, ledger, key, server mark)
lives in a temp dir: the run gives the lock no minutes and kuhy's records never
see it. Unlike e2e.py there is no test bot: the coach's real launcher starts CS2
(or joins a running one) to the local server, and a stand-in player fires into
CS2's window once he is in game: the plugin says he joined (ready.json) JOIN_S ago,
or a rep is over (before that a click could land in the main menu). For spray it
holds the button down HOLD_S (a spray, not a tap). The bot ends the reps; time's up
ends the session.

The input recorder is stopped for the run (its log would count as kuhy's play);
it starts again after. CS2 is closed again at the end.

Refuses when CS2 already runs (kuhy may be playing) or while a drill session runs.
A lock's input grab would eat every click: the run takes gatelock's agent release
(release.py; the lock steps back for this run only, no minutes credited) and gives
it back at the end. Desktop input: only while kuhy is away (his permission, 2026-12-15).
Exit 0 when every check passed; each check is printed.
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e", HERE / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(E2E)  # puts the repo root on sys.path
_RSPEC = importlib.util.spec_from_file_location("peekserver_release", HERE / "release.py")
RELEASE = importlib.util.module_from_spec(_RSPEC)
_RSPEC.loader.exec_module(RELEASE)

from coach import cs2ctl, e2eslot, launch, ledger, peekserver, serverdrills
from coach import practice as P

INPUTREC_UNIT = "cs2-coach-inputrec.service"
FIRE_S = 2.0
JOIN_S = 5.0
HOLD_S = {"spray": 1.5}  # drills scored per spray: hold the button (seconds)
SHOTS = Path(tempfile.gettempdir()) / "cs2coach-e2e-client"
REAL_RUNNING = cs2ctl.cs2_running  # e2e.sandbox fakes it; the real launcher needs the truth
REAL_WRITE = serverdrills.write_session  # e2e.sandbox makes it a test session (bot as me)


def _unit_active(unit: str) -> bool:
    return subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit], check=False).returncode == 0


def _unit(action: str, unit: str) -> None:
    subprocess.run(["systemctl", "--user", action, unit], check=False, capture_output=True)


def desktop_env(env: dict | None = None) -> None:
    """kuhy's X display for xdotool and screenshots. An agent's shell has no DISPLAY: without
    it every click and screenshot failed silently (a live run fired 0 shots, 2026-12-15)."""
    env = os.environ if env is None else env
    env.setdefault("DISPLAY", ":0")
    if (auth := Path.home() / ".Xauthority").exists():
        env.setdefault("XAUTHORITY", str(auth))


def refusal() -> str | None:
    """Why the run must not start now, or None. A lock is not a reason: the run takes
    the agent release (kuhy's locks never block agent work)."""
    if REAL_RUNNING():
        return "CS2 is running (kuhy may be playing): not now"
    if P.ACTIVE.exists():
        return "a drill session is running (data/active.json): not now"
    return None


def take_desktop(drill: str, minutes: float, run_s: float) -> tuple[object, str | None]:
    """gatelock's agent release for this run: (the release to end, why not now or None)."""
    rel = RELEASE.Release()
    word, line = rel.take(f"cs2-coach e2e_client --drill {drill}", minutes)
    print(f"lock release: {line}")
    return rel, RELEASE.refusal(word, line, E2E.lock_refusal(run_s) if word == "free" else None)


def digest(path: Path) -> str:
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security
    except OSError:
        return "missing"


def screenshot(name: str) -> None:
    SHOTS.mkdir(exist_ok=True)
    subprocess.run(["import", "-window", "root", str(SHOTS / f"{name}.png")], check=False, capture_output=True)


def fire(wid: str, hold: float = 0) -> None:
    """One left click into CS2's window (it gets the focus first), or the button held `hold` s."""
    press = ["mousedown", "1", "sleep", str(hold), "mouseup", "1"] if hold else ["click", "1"]
    subprocess.run(["xdotool", "windowactivate", "--sync", wid, *press], check=False, capture_output=True,
                   timeout=10 + hold)


def joined(drill: str, sid: str) -> bool:
    """The plugin says a player of session `sid` is in (ready.json "joined")."""
    return serverdrills.joined(drill, sid)


class StandIn(threading.Thread):
    """The player: once in game (joined JOIN_S ago, or a rep has ended), fires every FIRE_S
    seconds until the plugin's last line (complete or time's up) or stop()."""

    def __init__(self, drill: str, sid: str) -> None:
        super().__init__(daemon=True)
        self.drill, self.sid, self.done, self.shots = drill, sid, threading.Event(), 0
        self.since: float | None = None  # when the join was first seen

    def in_game(self, rs: list[dict]) -> bool:
        if self.since is None and joined(self.drill, self.sid):
            self.since = time.time()
        return any("result" in r for r in rs) or (self.since is not None and time.time() - self.since >= JOIN_S)

    def stop(self) -> None:
        self.done.set()

    def run(self) -> None:
        while not self.done.wait(FIRE_S):
            rs = serverdrills.rows(self.drill, self.sid)
            if any("event" in r for r in rs):
                return
            wid = cs2ctl.cs2_window()
            if wid and self.in_game(rs):
                if not self.shots:
                    screenshot("first-shot")
                fire(wid, HOLD_S.get(self.drill, 0))
                self.shots += 1


def sandbox(stack: ExitStack, tmp: Path, opts: dict, minutes: float, drill: str | None = None) -> None:
    """e2e.py's sandbox with the real parts put back: a normal (not test) session,
    the real launcher, the real `is CS2 running`."""
    E2E.sandbox(stack, tmp, opts, minutes, drill)
    write = functools.partial(REAL_WRITE, **opts)
    for target, name, value in [(serverdrills, "write_session", write), (P, "_launch", launch.launch),
                                (cs2ctl, "cs2_running", REAL_RUNNING)]:
        stack.enter_context(mock.patch.object(target, name, value))


def play(drill: str, timeout: float, say=print) -> tuple[dict | None, int]:
    """Start the drill; feed GSI and tick the coach while the stand-in plays. (session, shots)"""
    a = P.start(drill)
    say(f"session {a['server']} started on {a['map']} ({a['how']})")
    if not a["server"]:
        return a, 0
    player = StandIn(drill, a["server"])
    player.start()
    end, seen = time.time() + timeout, 0
    try:
        while time.time() < end and P.ACTIVE.exists():
            P.on_gsi(E2E.gsi_post(a["map"]))
            P.tick()
            rs = serverdrills.rows(drill, a["server"])
            for r in rs[seen:]:
                say(E2E.show(drill, r))
            seen = len(rs)
            time.sleep(E2E.TICK_S)
    finally:
        player.stop()
    screenshot("end")
    return a, player.shots


def checks(drill: str, a: dict, tmp: Path, ended: bool, stopped: bool, shots: int, real_before: str, real_after: str,
           closed: bool) -> list[tuple[str, bool]]:
    rs = serverdrills.rows(drill, a["server"]) if a.get("server") else []
    reps = [r for r in rs if "result" in r]
    tracker = json.loads((tmp / "tracker.json").read_text()) if (tmp / "tracker.json").exists() else {}
    logged = [s for s in tracker.get("sessions", []) if s.get("drill") == drill and s.get("date") == a.get("date")]
    return [
        ("the server came up and the plugin loaded the session", bool(a.get("server"))),
        ("CS2 joined and the drill ran reps (rep results)", bool(reps)),
        ("the stand-in player fired in game", shots > 0),
        ("the session ended on the plugin's word (complete or time's up)", any("event" in r for r in rs)),
        ("the mock coach logged the session", bool(logged)),
        ("the real ledger is untouched (no minutes for the lock)", real_before == real_after),
        ("the session ended (no active session left)", ended),
        ("the coach stopped the server", stopped),
        ("CS2 was closed again", closed),
    ]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--drill", default=E2E.DRILL, choices=[k for k, v in serverdrills.DRILLS.items() if v.selftest])
    ap.add_argument("--spots", type=int, default=2, help="how much test data the drill stages (peeks: spots)")
    ap.add_argument("--minutes", type=float, default=3)
    args = ap.parse_args(argv)
    desktop_env()
    if (why := refusal()):
        print(why)
        return 2
    if subprocess.run([str(peekserver.INSTALL), "--plugin"], check=False).returncode != 0:
        print("plugin build failed")
        return 1
    rel, why = take_desktop(args.drill, args.minutes + 10, args.minutes * 60 + 300)
    if why:
        print(why)
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="cs2coach-e2e-client-"))
    real_ledger = ledger.LEDGER
    before = digest(real_ledger)
    recorder = _unit_active(INPUTREC_UNIT)
    a: dict | None = None
    shots = 0
    try:
        opts = serverdrills.DRILLS[args.drill].selftest.stage(tmp, args.spots)  # type: ignore[union-attr]
        if recorder:
            _unit("stop", INPUTREC_UNIT)
        with ExitStack() as stack:
            sandbox(stack, tmp, opts, args.minutes, args.drill)
            ended = stopped = False
            try:
                a, shots = play(args.drill, args.minutes * 60 + 300)
                ended, stopped = not P.ACTIVE.exists(), not peekserver.running()
            finally:
                if P.ACTIVE.exists():
                    P.abort()
                peekserver.stop(force=True)
            closed = cs2ctl.quit_cs2()
            results = checks(args.drill, a or {}, tmp, ended, stopped, shots, before, digest(real_ledger), closed)
    finally:
        if recorder:
            _unit("start", INPUTREC_UNIT)
        E2E.cleanup(args.drill, (a or {}).get("server"))
        shutil.rmtree(tmp, ignore_errors=True)
        rel.end()  # CS2 is closed: the lock may come back
    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"screenshots: {SHOTS}")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(e2eslot.refused() or main())   # no build slot held for a wait
