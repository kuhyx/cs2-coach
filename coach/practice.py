"""Drill sessions started by the app and verified by the game.

start(drill) launches CS2 into the drill (map + cfg, run by cs2ctl's session hook on map load)
and opens a session; GSI posts map, mode and kills to /api/gsi, coach.inputrec records keys.
finish() logs it only if the game shows it was done: its map (or mode) loaded, all its active
minutes ("active_min": minutes with input, no AFK; the one count everywhere, kuhy 2026-12-18),
at least min_shots first shots. A short session still pays the lock its measured minutes (kuhy,
2026-12-17), but logs no drill; the day stays open.

Scores: "input" (key log), "kills_10min" (DM, GSI), "dm" (coach.dmdrill), "log" (a server
plugin's lines or CS2's log: coach.gamelog; none: typed), "self" (typed once verified). Lead-in:
coach.leadin. Launch: coach.cs2ctl. Lock rows: coach.ledger. Ranked match: coach.automatch.
CLI: python -m coach.practice --install-gsi | --start DRILL [--day DAY] | --live | --abort
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date
from pathlib import Path

from coach import (aborting, automatch, blocks, cs2ctl, dmblock, dmdrill, dmqueue, dmstripstart, gamelog, gsiclock, gsikeep, history, keyrec, leadin, matchfocus, matchnudge, matchqueue, offline,
                   peekserver, plugclock, pluginready, recording, refill, rejoin, serverdrills, sessionreview, today)
from coach.cs2ctl import NETCON_PORT, gsi_auth_ok, gsi_token, install_gsi  # noqa: F401  (re-exported)
from coach.inputrec import INPUTS
from coach.inputs import input_events
from coach.launch import PracticeError, busy, launch as _launch, one_start, target as _target
from coach.session_end import credit as _credit, finish  # noqa: F401  (re-exported: tests)
from coach.today import next_drill
from coach.paths import ROOT
from coach.session_math import SAMPLE_GAP, death_times, gun_times, kill_times  # noqa: F401
from coach.session_math import (gsi_sample as _sample, inside as _inside, kill_counts as _kill_counts, on_target as _on_target,
                                score as _score, windows as _windows)

DATA = ROOT / "data"
ACTIVE = DATA / "active.json"
SAMPLES = DATA / "active_samples.jsonl"
GSI_ALIVE = 25.0         # GSI beats every 10 s; older: game not reporting
MAX_SESSION = 3 * 3600   # drop sessions open longer
CLEARED_GRACE = 6.0      # all spots cleared: let him read it, then log
SWITCH_GRACE = 45.0      # a hotkey switch not landed: restart CS2
LOCK = threading.RLock()
MATCH = {"id": "match", "name": "Premier match", "minutes": 20, "min_shots": 10, "score": "none",
         "launch": {"modes": ["competitive", "premier", "scrimcomp2v2"]}}
# a real match, verified like a drill; Wingman: "scrimcomp2v2"


def on_gsi(body: dict) -> None:
    """Store one GSI post; with no session, a ranked match may open one (coach.automatch)."""
    gsiclock.arrive(body, lambda: _sample(body) | matchnudge.sample(body))
    with LOCK:
        gsiclock.drain(_take)


def _take(s: dict) -> None:
    a = _load_active()
    automatch.LAST_GSI[0] = s
    dmqueue.note(s)
    arrived = automatch.arrival(s)
    if a and s["t"] < a["started"] or not a and not (a := automatch.open_(s, arrived)):
        return  # none, or from before it
    gsikeep.append(SAMPLES, a["started"], s)
    if not a.get("cfg_sent") and _on_target(a, s) and a.get("exec") and cs2ctl.netcon([f"exec {a['exec']}"]):
        a["cfg_sent"] = time.time()
        _save_active(a)


# ---- session state

def _load_active() -> dict | None:
    try:
        return json.loads(ACTIVE.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _save_active(a: dict | None, why: str = "dropped") -> None:
    DATA.mkdir(exist_ok=True)
    if a is None:
        sessionreview.queue(history.record(ACTIVE, why, evidence))  # history, Claude's review
        recording.stop()  # its video
        ACTIVE.unlink(missing_ok=True)
        SAMPLES.unlink(missing_ok=True)
        cs2ctl.set_session_cfg(None)
        rejoin.stop_joins()
        peekserver.stop()  # if the coach started it
        return
    tmp = ACTIVE.with_suffix(".tmp")
    tmp.write_text(json.dumps(a, indent=1))
    tmp.replace(ACTIVE)


def _samples() -> list[dict]:
    return history.load(SAMPLES)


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
        return dmstripstart.after(_start(drill_id, day, part, avoid or []))


def _start(drill_id: str, day: str | None = None, part: int | None = None, avoid: list[str] | None = None) -> dict:
    t0 = time.time()
    with LOCK:
        a = _load_active()
        if a and not (a.get("auto") and automatch.end(a, 0)):  # his own match, over: ends first
            raise busy(a["drill"])
        d, mins, ahead, then = leadin.pick(_drill, drill_id, day, part)
        t = _target(d, avoid=avoid or [])
        # after a crash today: from its spot
        minutes, block = blocks.cut(d, mins if ahead else mins or d["minutes"], ahead)
        then = leadin.then_after(then, mins, minutes)
        opts = {} if ahead else history.resume(d["id"], t.get("map"), date.today().isoformat())
    # a server drill: its server loads the map meanwhile (outside LOCK)
    srv = t.get("server")
    if srv and refill.more(d, t["map"], ahead or date.today().isoformat()):
        opts |= {"more_maps": True}  # lap 1 cleared: another map (coach.refill)
    sid = peekserver.boot(srv, t["map"], minutes, **opts) if srv else None
    with LOCK:
        aborting.check(t0)
        if (a := _load_active()):
            raise busy(a["drill"])
        if srv and sid is None:
            t = _target(d, server=False)  # no server: the console version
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
        if srv:  # a server drill: when its server was up (None: never)
            a["ready_t"] = (serverdrills.seen_at(srv, sid) or a["started"]) if sid else None
        _save_active(a)
        SAMPLES.write_text("")
        if not sid:
            recording.start(a)  # a server drill's from its first rep, a match's on its map
        if how == "netcon" and t["exec"] and not t["cmd"]:
            a["cfg_sent"] = time.time() if cs2ctl.netcon([f"exec {t['exec']}"]) else None
            _save_active(a)
        return a


def abort(his: bool = False) -> None:
    """`his`: his click, not the lock's: the CS2 opened for it closes too."""
    aborting.note()
    with LOCK:
        if (a := _load_active()) and a.get("stage") != "score":
            _credit(a, evidence(a))  # minutes since the last tick
        opened = his and aborting.opened(a, _samples())
        _save_active(None)
    if a and opened:
        aborting.close(a["started"])


# ---- evidence

def _input_logs(since: float) -> list[Path]:
    return keyrec.logs_since(INPUTS, since)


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
    quiet: list = []
    for t, kind, code in matchnudge.watch(a, input_events(logs, a["started"], now), now, quiet):
        if not _inside(t, wins):
            continue
        minutes.add(int(t // 60))
        if kind in ("b+", "b-"):
            clicks.append((t, kind, code))
        if kind == "b+" and code == "1":
            shots += 1
    kills, hs = _kill_counts(a, samples)
    need_min = a.get("minutes") or d["minutes"]  # all of them
    active_min = len(minutes)
    last = samples[-1] if samples else None
    ev = {
        "elapsed_s": round(now - a["started"]), "on_map_min": round(on_map_s / 60, 1),
        "active_min": active_min, "need_min": need_min, "shots": shots, "need_shots": d.get("min_shots", 0),
        "kills": kills, "hs": hs,
        "gsi": bool(last) and now - last["t"] <= GSI_ALIVE, "on_map": bool(last) and _on_target(a, last),
        "seen_map": any(_on_target(a, s) for s in samples), "cs2": cs2ctl.cs2_running(),
        "wins": [[round(x), round(b)] for x, b in wins],  # on the map (sessionreview)
        "deaths_t": death_times(a, samples),  # review frames at his deaths
        "kills_t": kill_times(a, samples), "guns_t": gun_times(a, samples),  # their shots' labels
    }
    ev |= keyrec.evidence(logs, wins, minutes)  # was the key recorder running: before matchnudge, which reads "recorder"
    ev |= matchnudge.evidence(a, ev, samples, quiet, now)  # a match: idle_s
    ev |= gsiclock.evidence(samples)
    ev["ok_time"] = active_min >= need_min
    ev["this_min"] = int(now // 60) in minutes  # the minute now already counts (plugclock.write)
    ev["ok_shots"] = shots >= ev["need_shots"]
    ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
    ev["countable"] = ev["seen_map"] and ev["ok_shots"]  # its minutes pay the lock, short or not
    kind = d.get("score", "self")
    if not a.get("server"):  # a server drill on its console fallback may score another way
        kind = d.get("console_score", kind)
    if "ready_t" in a:  # a server drill: server up, him in (no_server, no_join)
        ev |= serverdrills.presence(a)
    ev |= pluginready.evidence(a, ev, now) | dmblock.ends(a, ev, samples, now)  # no_plugin, DM map end
    if kind == "log" and a.get("server"):  # a server drill: its plugin's result lines
        serverdrills.evidence(a["drill"], ev, a["server"], wins, d["metric"], clicks)
    elif kind == "dm":
        ev |= dmdrill.judge(a, samples, logs, clicks, wins, on_map_s)
    elif kind == "log":
        g = gamelog.score(d["metric"], wins, a["started"] - 60, a.get("map"), clicks)
        ev["score"], ev["log_lines"], ev["log"] = g.score, g.lines, g.detail
        ev["ask_score"] = g.lines == 0  # logging never came on: type it, marked "typed"
    else:
        ev["score"] = _score(d | {"score": kind}, logs, wins, on_map_s, ev)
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
    """Upkeep: log finished auto-scored sessions, drop stale ones. Logged on its minutes, or as
    he left its map: the next drill starts (outside LOCK: a slow boot)."""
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
        _credit(a, ev)  # minutes count as they come
        plugclock.write(a, ev, time.time())  # the plugin's clock: these minutes too
        keyrec.warn(a, ev, _save_active)  # a match without its key log
        matchnudge.check(a, ev)  # idle in a live match
        if a.get("auto"):  # his own match: no next drill after it
            automatch.end(a, automatch.AUTO_END_S)
            return None
        if (first := ev.get("joined_t") and not a.get("joined_t")):
            a["joined_t"] = ev["joined_t"]  # his first join, not a rejoin's
        if recording.follow(a, ev) or first:
            _save_active(a)
        pluginready.warn(a, ev, _save_active)  # on the map without the drill
        if _relaunch_if_stuck(a, ev) or rejoin.if_stuck(a, ev, _save_active) \
                or offline.if_stuck(a, ev, _drill, _save_active) or dmblock.close(a, ev) \
                or matchfocus.close(a, ev) or matchqueue.close(a, ev):  # no connect; DM off it; match: no CS2
            return None
        if _complete(a, ev):
            return refill.after(a, ev, _drill)
        if ev["verified"] and ev["seen_map"] and not ev["on_map"]:  # left the drill map (or CS2)
            try:
                finish()
            except PracticeError:
                return None  # self-scored: waits for the typed result
            if ev["cs2"]:  # he left the map, not the game: the next drill
                return leadin.after(a) or a["drill"]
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
    cleared = ev.get("map_done") or (ev.get("log") or {}).get("complete") and time.time() - ev["log"].get("ended_t", 0) >= CLEARED_GRACE
    if not ev["verified"] or (ev["active_min"] < (a.get("minutes") or d["minutes"]) and not cleared):
        return False
    if ev.get("ask_score"):
        return False  # its log never came on: typed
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
        pass  # e.g. a Workshop map to subscribe: the app shows it


if __name__ == "__main__":
    from coach.session_cli import main
    main()
