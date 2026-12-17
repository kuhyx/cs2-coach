"""Drill sessions started by the app and verified by the game.

start(drill) launches CS2 into the drill (map + cfg, run by cs2ctl's session hook on map load)
and opens a session; GSI posts map, mode and kills to /api/gsi, coach.inputrec records keys.
finish() logs it only if the game shows it was done: its map (or mode) loaded, on it for >=
MIN_SHARE of its minutes with input (no AFK), at least min_shots first shots.

Scores: "input" (key log), "kills_10min" (DM, GSI), "dm" (DM rules: coach.dmdrill), "log" (a
server plugin's lines or CS2's server log: coach.gamelog; none: typed, marked "typed"), "self"
(typed once verified). A drill's "lead_in" runs first: coach.leadin.

Launch, console: coach.cs2ctl. Lock rows: coach.ledger.
CLI: python -m coach.practice --install-gsi | --start DRILL [--day DAY] | --live | --abort
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date
from pathlib import Path

from coach import (cs2ctl, dmdrill, gamelog, history, leadin, ledger, peekserver, recording, serverdrills,
                   sessionreview, today)
from coach.cs2ctl import NETCON_PORT, gsi_auth_ok, gsi_token, install_gsi  # noqa: F401  (re-exported)
from coach.inputrec import INPUTS
from coach.inputs import input_events
from coach.launch import PracticeError, one_start
from coach.launch import launch as _launch
from coach.launch import target as _target
from coach.today import next_drill
from coach.paths import ROOT
from coach.session_math import SAMPLE_GAP  # noqa: F401
from coach.session_math import gsi_sample as _sample
from coach.session_math import inside as _inside
from coach.session_math import kill_counts as _kill_counts
from coach.session_math import on_target as _on_target
from coach.session_math import score as _score
from coach.session_math import windows as _windows

DATA = ROOT / "data"
ACTIVE = DATA / "active.json"
SAMPLES = DATA / "active_samples.jsonl"
MIN_SHARE = 0.8          # share of the drill's minutes that must be active on the drill map
GSI_ALIVE = 25.0         # GSI heartbeats every 10 s; older than this = game not reporting
MAX_SESSION = 3 * 3600   # abandon sessions left open longer than this
CLEARED_GRACE = 6.0      # replayed peeks: all spots cleared; let the player read it, then log
SWITCH_GRACE = 45.0      # a hotkey map switch not on the drill map by then: restart CS2 into it
LOCK = threading.RLock()
MATCH = {"id": "match", "name": "Premier match", "minutes": 20, "min_shots": 10, "score": "none",
         "launch": {"modes": ["competitive", "premier"]}}
"""Not a drill: a real match, verified like one (GSI mode, active minutes)."""


def on_gsi(body: dict) -> None:
    """Store one GSI post while a session runs; run the drill cfg once its map is up."""
    with LOCK:
        a = _load_active()
        s = _sample(body)
        _LAST_GSI[0] = s
        if not a:
            return
        with SAMPLES.open("a") as f:
            f.write(json.dumps(s) + "\n")
        if not a.get("cfg_sent") and _on_target(a, s) and a.get("exec") and cs2ctl.netcon([f"exec {a['exec']}"]):
            a["cfg_sent"] = time.time()
            _save_active(a)


_LAST_GSI: list[dict | None] = [None]


# ---- session state

def _load_active() -> dict | None:
    try:
        return json.loads(ACTIVE.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _save_active(a: dict | None, why: str = "dropped") -> None:
    DATA.mkdir(exist_ok=True)
    if a is None:
        sessionreview.queue(history.record(ACTIVE, why, evidence))  # every end: history, Claude's review
        recording.stop()  # its video
        ACTIVE.unlink(missing_ok=True)
        SAMPLES.unlink(missing_ok=True)
        cs2ctl.set_session_cfg(None)
        peekserver.stop()  # the server drill's server, if the coach started one (its demo ends)
        return
    tmp = ACTIVE.with_suffix(".tmp")
    tmp.write_text(json.dumps(a, indent=1))
    tmp.replace(ACTIVE)


def _samples() -> list[dict]:
    if not SAMPLES.exists():
        return []
    out = []
    for ln in SAMPLES.read_text().splitlines():
        try:
            out.append(json.loads(ln))
        except json.JSONDecodeError:
            continue
    return out


def _drill(drill_id: str) -> dict:
    from coach.gui_data import plan
    if drill_id == MATCH["id"]:
        return MATCH
    for d in plan()["drills"]:
        if d["id"] == drill_id:
            return d
    raise PracticeError("drill")


def start(drill_id: str, day: str | None = None, part: int | None = None) -> dict:
    with one_start(DATA / "starting.lock", drill_id):
        return _start(drill_id, day, part)


def _start(drill_id: str, day: str | None = None, part: int | None = None) -> dict:
    with LOCK:
        a = _load_active()
        if a:
            raise PracticeError("busy", a["drill"])
        d, mins, ahead, then = leadin.pick(_drill, drill_id, day, part)
        t = _target(d)
        # after a crash today: its minutes left, from its spot (history.resume)
        minutes, opts = (mins, {}) if ahead else history.resume(d["id"], mins or d["minutes"], t.get("map"),
                                                                date.today().isoformat())
    # Server drills: the server takes a while to load the map; GSI and the app keep going meanwhile.
    sid = peekserver.boot(t["server"], t["map"], minutes, **opts) if t.get("server") else None
    with LOCK:
        if (a := _load_active()):
            raise PracticeError("busy", a["drill"])
        if t.get("server") and sid is None:
            t = _target(d, server=False)  # the server would not come up: the console version
        cs2ctl.set_session_cfg(t["exec"])  # before the launch: the map load runs it
        try:
            how = _launch(t)
        except PracticeError:
            cs2ctl.set_session_cfg(None)
            peekserver.stop()
            raise
        a = {"drill": d["id"], "started": time.time(), "date": date.today().isoformat(), "for": ahead, "how": how,
             "map": t["map"], "id": t["id"], "mode": t["mode"], "modes": t["modes"], "exec": t["exec"], "stage": "run",
             "cmd": t["cmd"], "server": sid, "minutes": minutes, "then": then}
        _save_active(a)
        SAMPLES.write_text("")
        if not sid:
            recording.start()  # every session on video; a server drill's from its first rep (follow)
        if how == "netcon" and t["exec"] and not t["cmd"]:
            a["cfg_sent"] = time.time() if cs2ctl.netcon([f"exec {t['exec']}"]) else None
            _save_active(a)
        return a


def abort() -> None:
    with LOCK:
        _save_active(None)


# ---- evidence

def _input_logs(since: float) -> list[Path]:
    if not INPUTS.exists():
        return []
    return sorted(p for p in INPUTS.glob("*.csv.gz") if p.stat().st_mtime >= since)


def evidence(a: dict, now: float | None = None) -> dict:
    now = now or time.time()
    d = _drill(a["drill"])
    samples = _samples()
    wins = _windows(a, samples, now)
    on_map_s = sum(b - x for x, b in wins)
    logs = _input_logs(a["started"] - 60)
    minutes: set[int] = set()
    shots = 0
    clicks: list[tuple[float, str, str]] = []
    for t, kind, code in input_events(logs, a["started"], now):
        if not _inside(t, wins):
            continue
        minutes.add(int(t // 60))
        if kind in ("b+", "b-"):
            clicks.append((t, kind, code))
        if kind == "b+" and code == "1":
            shots += 1
    kills, hs = _kill_counts(a, samples)
    need_min = round((a.get("minutes") or d["minutes"]) * MIN_SHARE, 1)
    active_min = len(minutes)
    last = samples[-1] if samples else None
    ev = {
        "elapsed_s": round(now - a["started"]), "on_map_min": round(on_map_s / 60, 1),
        "active_min": active_min, "need_min": need_min, "shots": shots, "need_shots": d.get("min_shots", 0),
        "kills": kills, "hs": hs, "inputs": bool(logs),
        "gsi": bool(last) and now - last["t"] <= GSI_ALIVE, "on_map": bool(last) and _on_target(a, last),
        "seen_map": any(_on_target(a, s) for s in samples), "cs2": cs2ctl.cs2_running(),
        "wins": [[round(x), round(b)] for x, b in wins],  # on the map (sessionreview)
    }
    ev["ok_time"] = active_min >= need_min
    ev["ok_shots"] = shots >= ev["need_shots"]
    ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
    kind = d.get("score", "self")
    if not a.get("server"):  # a server drill on its console fallback may score another way
        kind = d.get("console_score", kind)
    if kind == "log" and a.get("server"):  # a server drill: its plugin's result lines
        serverdrills.evidence(a["drill"], ev, a["server"], wins, d["metric"], clicks)
    elif kind == "dm":
        ev |= dmdrill.judge(a, samples, logs, clicks, wins, on_map_s)
    elif kind == "log":
        g = gamelog.score(d["metric"], wins, a["started"] - 60, a.get("map"), clicks)
        ev["score"], ev["log_lines"], ev["log"] = g.score, g.lines, g.detail
        ev["ask_score"] = g.lines == 0  # logging never came on: type it, marked "typed"
    else:
        ev["score"] = _score(d | {"score": kind}, logs, wins, on_map_s, kills)
        ev["ask_score"] = kind == "self"
    return ev


# ---- finish

def _credit(a: dict, ev: dict) -> None:
    """Signed ledger rows for the lock: the session's minutes once verified, then top-ups."""
    had = a.get("credited_min", 0)
    got = ledger.credit(a, ev, had) if ev["verified"] else None
    if got is not None and got != had:
        a["credited"], a["credited_min"] = a.get("credited") or time.time(), got
        _save_active(a)


def finish(value: object = None) -> dict:
    """Log the running session if verified. Self-scored drills need `value` once verified."""
    from coach.gui_data import BadRequest, load_tracker, save_tracker
    with LOCK:
        a = _load_active()
        if not a:
            raise PracticeError("none")
        d = _drill(a["drill"])
        ev = a["evidence"] if a.get("stage") == "score" else evidence(a)
        if not ev["verified"]:
            raise PracticeError("unverified", ev)
        _credit(a, ev)
        score = ev["score"]
        learned = (ev.get("log") or {}).get("learned")
        if learned:  # lineup spots found this session count from the next one, scored or not
            gamelog.save_lineups(a.get("map") or "", learned)
        typed = bool(ev.get("ask_score", d.get("score", "self") == "self"))
        if typed:
            if value in (None, ""):
                a["stage"], a["evidence"] = "score", ev  # freeze the evidence, wait for the number
                _save_active(a)
                raise PracticeError("score", ev)
            try:
                score = float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError) as e:
                raise BadRequest("value") from e
        if d.get("score") == "none":  # a match: the ledger rows are the record
            _save_active(None, "match")
            return {"logged": None, "evidence": ev}
        if score is None:
            raise PracticeError("noscore", ev)
        t = load_tracker()
        keep = ("on_map_min", "active_min", "shots", "kills", "hs", "log", "rules")
        row = {"drill": d["id"], "date": a["date"], "value": score, "verified": True,
               "map": a.get("map") or a.get("mode"), "workshop": a.get("id"),
               "evidence": {k: ev[k] for k in keep if k in ev}} | ({"for": a["for"]} if a.get("for") else {})
        if typed and d.get("score") == "log":
            row["typed"] = True
        t["sessions"].append(row)
        save_tracker(t)
        _save_active(None, "logged")
        return {"logged": score, "evidence": ev}


def live() -> dict | None:
    with LOCK:
        a = _load_active()
        if not a:
            return None
        ev = a["evidence"] if a.get("stage") == "score" else evidence(a)
        return {k: a.get(k) for k in ("drill", "started", "date", "for", "map", "id", "mode", "how", "stage", "cfg_sent")} | {"evidence": ev, "hint": dmdrill.hint(a, ev)}


def tick() -> None:
    """Upkeep: auto-log finished auto-scored sessions, drop stale ones. Logged on its minutes,
    or as he left its map with CS2 up: the next drill starts (outside LOCK: a slow boot)."""
    if (after := _tick()) is not None:
        _advance(after)
    recording.collect(peekserver.running())  # the server's demos to demos/drills/


def _tick() -> str | list | None:
    with LOCK:
        a = _load_active()
        if not a or a.get("stage") == "score":
            return None
        if time.time() - a["started"] > MAX_SESSION:
            _save_active(None, "stale")
            return None
        ev = evidence(a)
        _credit(a, ev)  # minutes count as they come, not when the player leaves the map
        if recording.follow(a):
            _save_active(a)
        if _relaunch_if_stuck(a, ev):
            return None
        if _complete(a, ev):
            return a.get("then") or a["drill"]
        if ev["verified"] and ev["seen_map"] and not ev["on_map"]:  # left the drill map (or CS2)
            try:
                finish()
            except PracticeError:
                return None  # self-scored: now waits for the typed result; no score: left for the player
            if ev["cs2"]:  # he left the map, not the game: on to the next drill (kuhy)
                return a.get("then") or a["drill"]
        return None


def _relaunch_if_stuck(a: dict, ev: dict) -> bool:
    """A hotkey switch that did not land: restart CS2 into it."""
    if a.get("how") != "hotkey" or ev["seen_map"] or time.time() - a["started"] < SWITCH_GRACE:
        return False
    a["how"] = "relaunched"
    _save_active(a)
    if cs2ctl.quit_cs2():
        _launch({"cmd": a.get("cmd"), "exec": a.get("exec")})
    return True


def _complete(a: dict, ev: dict) -> bool:
    """The drill's full minutes are in and it scores itself: log it now. True if logged."""
    d = _drill(a["drill"])
    if d["id"] == MATCH["id"] or d.get("score", "self") == "self":
        return False
    cleared = (ev.get("log") or {}).get("complete") and time.time() - ev["log"].get("ended_t", 0) >= CLEARED_GRACE
    if not ev["verified"] or (ev["active_min"] < (a.get("minutes") or d["minutes"]) and not cleared):
        return False
    if ev.get("ask_score"):
        return False  # a log drill whose log never came on: the player types the result
    try:
        finish()
    except PracticeError:
        return False
    return True


def _advance(after: str | list) -> None:
    """Start the day's next drill (after a lead-in: its drill) right away."""
    nxt = after if isinstance(after, list) else [next_drill(after)]
    if nxt[0] is None:
        return
    try:
        start(*nxt)
    except PracticeError:
        pass  # e.g. its Workshop map needs subscribing: the app shows it


if __name__ == "__main__":
    from coach.session_cli import main
    main()
