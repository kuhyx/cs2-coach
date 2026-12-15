"""Headless end-to-end test of the replayed peek drill: no CS2 client, no player.

    uv run python tools/peekserver/e2e.py [--spots 2] [--minutes 8]

It runs the real coach flow: practice.start("peeks") boots the dedicated server
(coach.peekserver), the PeekReplay plugin loads the session, then plays it with a
CT bot as me (session.json "test": true): the killer's replayed path, the real
fight, death and headshot events, result lines, spots cleared, "complete". The
coach scores those lines, practice.tick() logs the session and stops the server.

Faked: only what needs a person. GSI posts (the client on the server's map) and
mouse clicks (the input log). Sandboxed: the coach's state (active session,
tracker, ledger, server mark) lives in a temp dir, so kuhy's records, the lock
and a running coach GUI never see the test. CS2 is not started.

Exit 0 when every check passed; each check is printed.
"""
from __future__ import annotations

import argparse
import functools
import json
import shutil
import subprocess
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

from coach import cs2ctl, gui_data, ledger, peekreplay, peekserver, today
from coach import practice as P

MAP = "de_dust2"
RIFLES = {"weapon_ak47", "weapon_m4a1", "weapon_m4a1_silencer", "weapon_sg556", "weapon_aug", "weapon_famas",
          "weapon_galilar", "weapon_awp"}
TICK_S = 3.0


def pick(spots: list[dict], n: int) -> list[dict]:
    """The `n` spots a bot playing me can win (all real duels): I had a rifle, the killer was hurt."""
    return sorted(spots, key=lambda s: (s["me"]["weapon"] not in RIFLES, s["killer"].get("health") or 100))[:n]


def gsi_post(mp: str = MAP) -> dict:
    """What a client on the server's map posts (the player is the provider)."""
    return {"provider": {"steamid": "1"}, "map": {"name": mp, "phase": "live"},
            "player": {"steamid": "1", "activity": "playing", "match_stats": {}, "state": {}}}


def clicks(_paths: list[Path], lo: float, hi: float) -> Iterator[tuple[float, str, str]]:
    """A left click every half second (the drill's shot count and active minutes)."""
    t = lo
    while t < hi:
        yield t, "b+", "1"
        yield t + 0.05, "b-", "1"
        t += 0.5


def sandbox(stack: ExitStack, tmp: Path, spots: list[dict], minutes: float) -> None:
    """The coach's state in `tmp`; only the server and its plugin are real."""
    (tmp / "peeks").mkdir()
    peekreplay.replay_file(MAP, tmp / "peeks").write_text(json.dumps(spots))
    if gui_data.DATA.exists():  # the real plan settings (start date, rotation), copied
        shutil.copy(gui_data.DATA, tmp / "tracker.json")
    (tmp / "hmac.key").write_bytes(b"e2e-test-key")
    write = functools.partial(peekreplay.write_session, wins_needed=1, folder=tmp / "peeks", test=True)
    for target, name, value in [
        (P, "DATA", tmp), (P, "ACTIVE", tmp / "active.json"), (P, "SAMPLES", tmp / "active_samples.jsonl"),
        (gui_data, "DATA", tmp / "tracker.json"), (ledger, "LEDGER", tmp / "ledger.json"),
        (ledger, "KEY_FILE", tmp / "hmac.key"), (peekserver, "MARK", tmp / "peekserver.json"),
        (P, "_launch", lambda t: "e2e"), (P, "_advance", lambda after: None),
        (P, "_input_logs", lambda since: [tmp / "inputs.csv.gz"]), (P, "input_events", clicks),
        (cs2ctl, "set_session_cfg", lambda name: None), (cs2ctl, "cs2_running", lambda: True),
        (today, "minutes_for", lambda drill, day=None: minutes), (peekreplay, "write_session", write),
    ]:
        stack.enter_context(mock.patch.object(target, name, value))


def play(timeout: float, say=print) -> dict | None:
    """Start the drill, feed GSI, tick the coach until it logs the session (or `timeout`)."""
    a = P.start("peeks")
    say(f"session {a['server']} started on {a['map']} ({a['how']})")
    if not a["server"]:
        return a
    end = time.time() + timeout
    seen = 0
    while time.time() < end and P.ACTIVE.exists():
        P.on_gsi(gsi_post(a["map"]))
        P.tick()
        rs = peekreplay.rows(a["server"])
        for r in rs[seen:]:
            say("  " + json.dumps({k: r.get(k) for k in ("spot", "label", "result", "head_first", "engage",
                                                          "secs", "event", "cleared")
                                   if r.get(k) is not None}))
        seen = len(rs)
        time.sleep(TICK_S)
    return a


def checks(a: dict, tmp: Path, ended: bool, stopped: bool) -> list[tuple[str, bool]]:
    """What a finished, logged session must show (`ended`, `stopped`: taken before the cleanup)."""
    rs = peekreplay.rows(a["server"]) if a.get("server") else []
    reps = [r for r in rs if "result" in r]
    tracker = json.loads((tmp / "tracker.json").read_text()) if (tmp / "tracker.json").exists() else {}
    logged = [s for s in tracker.get("sessions", []) if s.get("drill") == "peeks" and s.get("date") == a["date"]
              and (s.get("evidence") or {}).get("log", {}).get("ended") is not None]
    credit = ledger._read(tmp / "ledger.json")
    g = peekreplay.score(rs)
    return [
        ("the server came up and the plugin loaded the session", bool(a.get("server"))),
        ("reps ran and wrote result lines", bool(reps)),
        ("the bot engaged on his own (replay -> fight)", any(r.get("engage") for r in reps)),
        ("a rep was won by a kill", any(r.get("won") for r in reps)),
        ("a first hit was told head or body", any(r.get("head_first") is not None for r in reps)),
        ("all spots cleared: the plugin says complete", g["complete"]),
        ("the coach logged the session (verified, scored)", bool(logged) and logged[-1]["value"] == g["head_first_pct"]),
        ("the lock got signed minutes", bool(credit)),
        ("the session ended (no active session left)", ended),
        ("the coach stopped the server", stopped),
    ]


def cleanup(sid: str | None) -> None:
    """The plugin's session file of this test, if it is still the current one."""
    d = peekreplay.server_dir()
    try:
        if sid and json.loads((d / "session.json").read_text()).get("id") == sid:
            (d / "session.json").unlink()
            (d / "ready.json").unlink(missing_ok=True)
    except (OSError, json.JSONDecodeError):
        pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spots", type=int, default=2)
    ap.add_argument("--minutes", type=float, default=8)
    ap.add_argument("--keep", action="store_true", help="keep the temp dir")
    args = ap.parse_args(argv)
    if P.ACTIVE.exists():
        print("a drill session is running (data/active.json): not now")
        return 2
    if subprocess.run([str(peekserver.INSTALL), "--plugin"], check=False).returncode != 0:
        print("plugin build failed")
        return 1
    spots = pick(json.loads(peekreplay.replay_file(MAP).read_text()), args.spots)
    tmp = Path(tempfile.mkdtemp(prefix="cs2coach-e2e-"))
    a: dict | None = None
    try:
        with ExitStack() as stack:
            sandbox(stack, tmp, spots, args.minutes)
            ended = stopped = False
            try:
                a = play(args.minutes * 60 + 60)
                ended, stopped = not P.ACTIVE.exists(), not peekserver.running()
            finally:
                if P.ACTIVE.exists():
                    P.abort()
                peekserver.stop(force=True)
            results = checks(a or {}, tmp, ended, stopped)
    finally:
        cleanup((a or {}).get("server"))
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    for name, ok in results:
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    sys.exit(main())
