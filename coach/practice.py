"""Drill sessions started by the app and verified by the game.

start(drill) launches CS2 into the drill (map + cfg, run by cs2ctl's session hook on map load)
and opens a session; GSI posts map, mode and kills to /api/gsi, coach.inputrec records keys.
finish() logs it only if the game shows it was done: its map (or mode) loaded, all its minutes
active on it (minutes with input, no AFK: "active_min", the one count of minutes everywhere: the
lock, today's plan, the week, the plugin's clock; kuhy, 2026-12-18: "use THE SAME EXACT LOGIC
EVERYWHERE"), at least min_shots first shots. A short session
(kuhy, 2026-12-17: "I should get those 44/72 minutes") still pays the lock its measured minutes
(map or mode reached, min_shots fired): Finish ends it with them, but logs no drill and the day
stays open.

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

from coach import (blocks, cs2ctl, dmblock, dmdrill, gamelog, history, leadin, matchfocus, offline, peekserver, plugclock,
                   pluginready, recording, refill, rejoin, serverdrills, sessionreview, today)
from coach.cs2ctl import NETCON_PORT, gsi_auth_ok, gsi_token, install_gsi  # noqa: F401  (re-exported)
from coach.inputrec import INPUTS
from coach.inputs import input_events
from coach.launch import PracticeError, one_start
from coach.launch import launch as _launch
from coach.launch import target as _target
from coach.session_end import credit as _credit  # noqa: F401  (re-exported: tests)
from coach.session_end import finish
from coach.today import next_drill
from coach.paths import ROOT
from coach.session_math import SAMPLE_GAP  # noqa: F401
from coach.session_math import death_times, gun_times, kill_times
from coach.session_math import gsi_sample as _sample
from coach.session_math import inside as _inside
from coach.session_math import kill_counts as _kill_counts
from coach.session_math import on_target as _on_target
from coach.session_math import score as _score
from coach.session_math import windows as _windows

DATA = ROOT / "data"
ACTIVE = DATA / "active.json"
SAMPLES = DATA / "active_samples.jsonl"
GSI_ALIVE = 25.0         # GSI heartbeats every 10 s; older than this = game not reporting
MAX_SESSION = 3 * 3600   # abandon sessions left open longer than this
CLEARED_GRACE = 6.0      # replayed peeks: all spots cleared; let the player read it, then log
SWITCH_GRACE = 45.0      # a hotkey map switch not on the drill map by then: restart CS2 into it
LOCK = threading.RLock()
MATCH = {"id": "match", "name": "Premier match", "minutes": 20, "min_shots": 10, "score": "none",
         "launch": {"modes": ["competitive", "premier", "scrimcomp2v2"]}}
"""Not a drill: a real match, verified like one (GSI mode, active minutes). Wingman is
"scrimcomp2v2" in GSI."""
AUTO_END_S = 90.0  # an auto match session: this long off its match, it ends (credited, logged)


def on_gsi(body: dict) -> None:
    """Store one GSI post while a session runs; run the drill cfg once its map is up. With no
    session, a ranked match he queued himself opens one (_auto_match)."""
    with LOCK:
        a = _load_active()
        s = _sample(body)
        _LAST_GSI[0] = s
        arrived = _arrival(s)
        if not a and not (a := _auto_match(s, arrived)):
            return
        with SAMPLES.open("a") as f:
            f.write(json.dumps(s) + "\n")
        if not a.get("cfg_sent") and _on_target(a, s) and a.get("exec") and cs2ctl.netcon([f"exec {a['exec']}"]):
            a["cfg_sent"] = time.time()
            _save_active(a)


_LAST_GSI: list[dict | None] = [None]
_ARRIVED: dict = {"posts": 0, "map": None, "t": None}  # GSI's map and when it came up


def _arrival(s: dict) -> float | None:
    """When GSI's map came up, as this process saw it: None for the map it found at its first
    post (it may be the map a drill left him on)."""
    if s.get("map") != _ARRIVED["map"] or not _ARRIVED["posts"]:
        _ARRIVED.update(map=s.get("map"), t=s["t"] if _ARRIVED["posts"] else None)
    _ARRIVED["posts"] += 1
    return _ARRIVED["t"]


def _auto_match(s: dict, arrived: float | None) -> dict | None:
    """A ranked match (Premier, Competitive, Wingman) he queued on his own: a match session
    opens itself, so its minutes pay the lock and its game minutes without the lock's ▶
    (kuhy, 2026-12-18, "how do you plan to enforce filling those 3 hours of games?", then
    "a + b please"). Only on a map he reached after the last session ended (a drill leaves him
    on its map), not a Workshop map, not with the coach's server up, not while CS2 plays a demo."""
    mp = str(s.get("map") or "")
    if not (s.get("me") and s.get("mode") in MATCH["launch"]["modes"] and mp and "workshop" not in mp):
        return None
    if arrived is None or arrived <= _last_end() or peekserver.running() or cs2ctl.demo_open():
        return None
    a = {"drill": MATCH["id"], "auto": True, "started": time.time(), "date": date.today().isoformat(),
         "for": None, "how": "auto", "map": mp, "id": None, "mode": None, "modes": [s["mode"]], "exec": None,
         "stage": "run", "cmd": None, "server": None, "minutes": MATCH["minutes"], "then": None, "block": None}
    _save_active(a)
    SAMPLES.write_text("")
    return a


def _last_end() -> float:
    """When the last session ended (its history line), 0 if never."""
    try:
        return history.HISTORY.stat().st_mtime
    except OSError:
        return 0.0


def _on_match(a: dict, s: dict) -> bool:
    return _on_target(a, s) and s.get("map") == a["map"]


def _end_auto(a: dict, grace: float) -> bool:
    """End auto match session `a` once off its match for `grace` s (0: off it now, or GSI quiet).
    True if it ended: credited, a verified one logged like a ▶ match, else partial or dropped."""
    samples, now = _samples(), time.time()
    last = max((x["t"] for x in samples if _on_match(a, x)), default=a["started"])
    if not grace:
        if samples and _on_match(a, samples[-1]) and now - samples[-1]["t"] <= GSI_ALIVE:
            return False
    elif now - last < grace:
        return False
    try:
        finish()
    except PracticeError:
        _save_active(None)  # nothing countable: no minutes, no shots
    return True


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


def start(drill_id: str, day: str | None = None, part: int | None = None, avoid: list[str] | None = None) -> dict:
    """`avoid`: maps not to start on (a server drill's maps cleared today, _again)."""
    with one_start(DATA / "starting.lock", drill_id):
        return _start(drill_id, day, part, avoid or [])


def _start(drill_id: str, day: str | None = None, part: int | None = None, avoid: list[str] | None = None) -> dict:
    with LOCK:
        a = _load_active()
        if a and not (a.get("auto") and _end_auto(a, 0)):  # his own match over: it ends first
            raise PracticeError("busy", a["drill"])
        d, mins, ahead, then = leadin.pick(_drill, drill_id, day, part)
        t = _target(d, avoid=avoid or [])
        # after a crash today: from its spot (history.resume); its minutes are the day's left
        minutes, block = blocks.cut(d, mins if ahead else mins or d["minutes"], ahead)
        opts = {} if ahead else history.resume(d["id"], t.get("map"), date.today().isoformat())
    # Server drills: the server takes a while to load the map; GSI and the app keep going meanwhile.
    srv = t.get("server")
    if srv and refill.more(d, t["map"], ahead or date.today().isoformat()):
        opts |= {"more_maps": True}  # lap 1 cleared: another map (coach.refill)
    sid = peekserver.boot(srv, t["map"], minutes, **opts) if srv else None
    with LOCK:
        if (a := _load_active()):
            raise PracticeError("busy", a["drill"])
        if srv and sid is None:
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
             "cmd": t["cmd"], "server": sid, "minutes": minutes, "then": then, "block": block}
        if srv:  # a server drill: when its server was up (None: never), for history's reasons
            a["ready_t"] = (serverdrills.seen_at(srv, sid) or a["started"]) if sid else None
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
        if (a := _load_active()) and a.get("stage") != "score":
            _credit(a, evidence(a))  # minutes played since the last tick still count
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
    need_min = a.get("minutes") or d["minutes"]  # all of them: 80 % logged 47' with 38 played
    active_min = len(minutes)
    last = samples[-1] if samples else None
    ev = {
        "elapsed_s": round(now - a["started"]), "on_map_min": round(on_map_s / 60, 1),
        "active_min": active_min, "need_min": need_min, "shots": shots, "need_shots": d.get("min_shots", 0),
        "kills": kills, "hs": hs, "inputs": bool(logs),
        "gsi": bool(last) and now - last["t"] <= GSI_ALIVE, "on_map": bool(last) and _on_target(a, last),
        "seen_map": any(_on_target(a, s) for s in samples), "cs2": cs2ctl.cs2_running(),
        "wins": [[round(x), round(b)] for x, b in wins],  # on the map (sessionreview)
        "deaths_t": death_times(a, samples),  # the review's frames at his deaths (reviewframes)
        "kills_t": kill_times(a, samples), "guns_t": gun_times(a, samples),  # and their shots' labels
    }
    ev["ok_time"] = active_min >= need_min
    ev["this_min"] = int(now // 60) in minutes  # the minute now already counts (plugclock.write)
    ev["ok_shots"] = shots >= ev["need_shots"]
    ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
    ev["countable"] = ev["seen_map"] and ev["ok_shots"]  # its minutes pay the lock, short or not
    kind = d.get("score", "self")
    if not a.get("server"):  # a server drill on its console fallback may score another way
        kind = d.get("console_score", kind)
    if "ready_t" in a:  # a server drill: its server up, him in (history's no_server, no_join)
        ev |= serverdrills.presence(a)
    ev |= pluginready.evidence(a, ev, now)  # on the map, its plugin not running (history's no_plugin)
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


def live() -> dict | None:
    with LOCK:
        a = _load_active()
        if not a:
            return None
        ev = a["evidence"] if a.get("stage") == "score" else evidence(a)
        return {k: a.get(k) for k in ("drill", "started", "date", "for", "map", "id", "mode", "how", "stage", "cfg_sent", "block")} | {"evidence": ev, "hint": dmdrill.hint(a, ev)}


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
        plugclock.write(a, ev, time.time())  # the plugin's clock: these minutes too
        if a.get("auto"):  # his own match: no next drill after it
            _end_auto(a, AUTO_END_S)
            return None
        if (first := ev.get("joined_t") and not a.get("joined_t")):
            a["joined_t"] = ev["joined_t"]  # his first join kept, not a rejoin's or a hot reload's
        if recording.follow(a) or first:
            _save_active(a)
        pluginready.warn(a, ev, _save_active)  # on the map without the drill: he hears it now
        if _relaunch_if_stuck(a, ev) or rejoin.if_stuck(a, ev, _save_active) \
                or offline.if_stuck(a, ev, _drill, _save_active) or dmblock.close(a, ev) \
                or matchfocus.close(a, ev):  # a connect not landed; DM: 20 min off it; ▶ match: out of CS2
            return None
        if _complete(a, ev):
            return a.get("then") or refill.again(a, ev, _drill) or a["drill"]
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
    if a.get("how") != "hotkey" or ev["seen_map"] or time.time() - max(a["started"], a.get("offline_t") or 0) < SWITCH_GRACE:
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
