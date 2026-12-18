"""Drills that run on the local dedicated server (tools/peekserver/), by drill id.

A server drill is a CounterStrikeSharp plugin (plugins/<Plugin>/, which compiles in the
shared plugins/DrillCore) plus a coach module that writes its data and scores its
results. They talk through files in the server's game/csgo/<plugin lowercased>/:

    session.json   written here before the server starts:
                   {"id", "map", "minutes"} | drill.session(map, **opts) | {"test": true}
    ready.json     the plugin, once the map is up: {"session", "map", "t", "joined"}
                   ("joined" turns true when a player is in)
    results.jsonl  the plugin: a line per rep {"t", "session", "map", ...} and a last line
                   {"t", "session", "map", "event": "complete" | "timeup", ...}; a ready_row
                   plugin's first line {"t", "session", "map", "event": "ready"} (coach.pluginready)
    played.json    the coach, each tick (clock()): his active minutes, the plugin's clock

A new drill: its plugin, its coach module, one ServerDrill in DRILLS, and in
drills/drills.json `"launch": {"maps": [...], "server": true}` with `"score": "log"`.
coach.launch then sends it to the server (else its console fallback), coach.practice
boots the server with its session and scores it from its lines, and
tools/peekserver/e2e.py --drill <id> plays it with bots (its SelfTest).
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from coach import (nadedrill, nadetest, peekreplay, peektest, spraydrill, strafedrill, strafeflow, timingsdrill, tradedrill, utildrill,
                   xhairreplay)


@dataclass(frozen=True)
class SelfTest:
    """How tools/peekserver/e2e.py plays the drill with no player (session "test": true)."""
    map: str
    stage: Callable[[Path, int], dict]                       # (temp dir, n) -> session opts; puts test data there
    checks: Callable[[list[dict]], list[tuple[str, bool]]]   # the drill's own checks on its rep lines
    show: tuple[str, ...] = ()                               # result line keys printed while it runs
    timescale: float = 1.0                                   # the game this many times faster (host_timescale)
    minutes: float = 8                                       # the session's minutes (the coach's clock, e2e --minutes)
    end: str = "complete"                                    # how the plugin ends the session: its end row's event


@dataclass(frozen=True)
class ServerDrill:
    id: str                                   # the drills.json id
    plugin: str                               # plugins/<plugin>/<plugin>.dll; data in csgo/<plugin lowercased>/
    maps: Callable[[list[str]], list[str]]    # of the drill's maps, those with data for a session
    session: Callable[..., dict]              # session(map, **opts) -> the drill's fields of session.json
    score: Callable[..., dict]                # score(rows, wins=None) -> {<metric>, "complete", "ended", "ended_t", ...}
    client_cfg: str | None = None             # the client execs it before joining (the plugin's key binds)
    live_shots: bool = False                  # shots count only inside reps (rows' t - secs .. t)
    gate: Callable[[dict], str | None] | None = None  # gate(score) -> why it can't count ("ok_reps")
    ready_row: bool = False                   # the plugin writes {"event": "ready"} on load (coach.pluginready)
    clock: bool = False                       # runs until its clock: "complete" pays no short minutes (but a self-test's)
    selftest: SelfTest | None = None
    refill: bool = False                      # all cleared, minutes left: again on a map not cleared today


DRILLS: dict[str, ServerDrill] = {
    "peeks": ServerDrill(
        "peeks", "PeekReplay", peekreplay.replay_maps, peekreplay.session, peekreplay.score,
        client_cfg=peekreplay.CLIENT_CFG, refill=True,
        selftest=SelfTest(peektest.TEST_MAP, peektest.stage, peektest.checks,
                          ("spot", "label", "lap", "result", "head_first", "counted", "speed", "stop", "engage", "secs", "event"),
                          minutes=peektest.MINUTES, end="timeup")),
    "xhair": ServerDrill(
        "xhair", "XhairReplay", xhairreplay.maps, xhairreplay.session, xhairreplay.score,
        client_cfg=xhairreplay.CLIENT_CFG, live_shots=True,
        selftest=SelfTest(xhairreplay.TEST_MAP, xhairreplay.test_stage, xhairreplay.test_checks,
                          ("spot", "label", "result", "off_deg", "match_deg", "hits", "head_hits", "event"))),
    "strafe": ServerDrill(
        "strafe", "StrafeDrill", strafedrill.maps, strafedrill.session, strafedrill.score,
        client_cfg=strafedrill.CLIENT_CFG,
        selftest=SelfTest(strafedrill.TEST_MAP, strafedrill.test_stage, strafedrill.test_checks,
                          ("spot", "label", "kind", "result", "speed", "limit", "moving", "event"))),
    "spray": ServerDrill(
        "spray", "SprayDrill", spraydrill.maps, spraydrill.session, spraydrill.score,
        client_cfg=spraydrill.CLIENT_CFG,
        selftest=SelfTest(spraydrill.TEST_MAP, spraydrill.test_stage, spraydrill.test_checks,
                          ("spot", "label", "result", "bullets", "hits", "hits_of_10", "sight", "short", "event"))),
    "nades": ServerDrill(
        "nades", "NadeDrill", nadedrill.maps, nadedrill.session, nadedrill.score,
        client_cfg=nadedrill.CLIENT_CFG,
        selftest=SelfTest(nadetest.TEST_MAP, nadetest.test_stage, nadetest.test_checks,
                          ("spot", "label", "nade", "first", "result", "dist", "how", "event"), 4.0)),
    "util": ServerDrill(
        "util", "UtilityDrill", utildrill.maps, utildrill.session, utildrill.score,
        client_cfg=utildrill.CLIENT_CFG, clock=True,
        selftest=SelfTest(utildrill.TEST_MAP, utildrill.test_stage, utildrill.test_checks,
                          ("spot", "label", "nade", "first", "result", "hit", "self", "match", "how", "event"))),
    "timings": ServerDrill(
        "timings", "TimingsDrill", timingsdrill.maps, timingsdrill.session, timingsdrill.score,
        client_cfg=timingsdrill.CLIENT_CFG, gate=timingsdrill.gate,
        selftest=SelfTest(timingsdrill.TEST_MAP, timingsdrill.test_stage, timingsdrill.test_checks,
                          ("route", "label", "result", "secs", "par_s", "event"))),
    "flow": ServerDrill(
        "flow", "StrafeFlow", strafeflow.maps, strafeflow.session, strafeflow.score,
        client_cfg=strafeflow.CLIENT_CFG, ready_row=True, gate=strafeflow.gate,
        selftest=SelfTest(strafeflow.TEST_MAP, strafeflow.test_stage, strafeflow.test_checks,
                          ("stop", "level", "dir", "result", "stop_ms", "cue_speed", "gap_ms", "streak", "event"))),
    "trade": ServerDrill(
        "trade", "TradeDrill", tradedrill.maps, tradedrill.session, tradedrill.score,
        client_cfg=tradedrill.CLIENT_CFG,
        selftest=SelfTest(tradedrill.TEST_MAP, tradedrill.test_stage, tradedrill.test_checks,
                          ("spot", "label", "result", "secs", "cue_s", "my_hits", "killer_placed", "event"))),
}


def get(drill: str) -> ServerDrill | None:
    return DRILLS.get(drill)


def server_home() -> Path:
    base = os.environ.get("CS2COACH_SERVER_HOME") or os.path.join(
        os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "cs2-coach")
    return Path(base)


TREE = "cs2-server"  # the server's folder in server_home(); the bot e2e's copy: coach.testserver


def server_root() -> Path:
    return server_home() / TREE


def folder(drill: str) -> Path:
    """The drill's data folder on the server (the plugin's Drill.Dir)."""
    return server_root() / "game" / "csgo" / DRILLS[drill].plugin.lower()


def write_session(drill: str, mp: str, sid: str, minutes: float, dest: Path | None = None, test: bool = False,
                  **opts: object) -> Path:
    """The plugin's session.json for map `mp`; `opts` go to the drill's session(). `test`:
    the headless self-test (tools/peekserver/e2e.py), a bot plays me. Every drill plugin
    is loaded, so the other drills' sessions go: one drill plays at a time."""
    if dest is None:
        for other in DRILLS.keys() - {drill}:
            (folder(other) / "session.json").unlink(missing_ok=True)
    dest = dest or folder(drill)
    dest.mkdir(parents=True, exist_ok=True)
    body = {"id": sid, "map": mp, "minutes": minutes} | DRILLS[drill].session(mp, **opts) \
        | ({"test": True} if test else {}) | ({"timescale": ts} if test and (ts := _timescale(drill)) != 1 else {})
    f = dest / "session.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(body, separators=(",", ":")))
    tmp.replace(f)
    (dest / "ready.json").unlink(missing_ok=True)
    return f


def clock(a: dict, ev: dict, now: float) -> None:
    """played.json for the running session's plugin: the minutes counted the coach's way (kuhy,
    2026-12-18: "minutes and time should ALWAYS be counted EVERYWHERE the SAME WAY, on map ...").
    "active_min": minutes with input on the map so far (the session ends on these, its "timeup");
    "before": those before "minute" (the minute of now): the plugin counts on from that minute's
    start, as if he plays on, so its clock runs smoothly and stops while he is idle."""
    if not (sid := a.get("server")) or str(a.get("drill")) not in DRILLS:
        return
    minute = int(now // 60)
    body = {"session": sid, "active_min": ev["active_min"], "before": ev["active_min"] - bool(ev.get("this_min")),
            "minute": minute, "t": round(now, 1)}
    f = folder(str(a["drill"])) / "played.json"
    try:
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(body, separators=(",", ":")))
        tmp.replace(f)
    except OSError:
        pass  # no server folder: the plugin keeps its own clock


def _timescale(drill: str) -> float:
    """A self-test's game speed (SelfTest.timescale; the e2e's run time, kuhy: "make this e2e 10x faster")."""
    st = DRILLS[drill].selftest
    return st.timescale if st else 1.0


def _ready(drill: str, dest: Path | None = None, name: str = "ready.json") -> dict:
    try:
        r = json.loads(((dest or folder(drill)) / name).read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return r if isinstance(r, dict) else {}


def ready(drill: str, sid: str, dest: Path | None = None) -> bool:
    """The plugin has the map up with session `sid` (it writes ready.json)."""
    return _ready(drill, dest).get("session") == sid


def ready_session(drill: str, dest: Path | None = None) -> str | None:
    """The session the plugin has up now, if any."""
    return _ready(drill, dest).get("session")


def joined(drill: str, sid: str, dest: Path | None = None) -> bool:
    """A player of session `sid` is in (ready.json "joined")."""
    r = _ready(drill, dest)
    return r.get("session") == sid and r.get("joined") is True


def seen_at(drill: str, sid: str, dest: Path | None = None) -> float | None:
    """When the plugin last wrote ready.json for session `sid` (map up, or a player joining)."""
    t = (r := _ready(drill, dest)).get("t")
    return float(t) if r.get("session") == sid and isinstance(t, (int, float)) else None


def presence(a: dict) -> dict:
    """Whether the server drill session's server was ready and he joined, each with when
    (review 1797519256: "dropped" off the map lumped a server never up, no connect and a quit).
    "ready_t" is set at its start (None: the server never came up), "joined_t" by the first tick
    that saw him in (else ready.json's time, once he is in)."""
    sid, ready_t = a.get("server"), a.get("ready_t")
    joined_t = a.get("joined_t") or (seen_at(a["drill"], sid) if sid and joined(a["drill"], sid) else None)
    return {"server_ready": ready_t is not None, "ready_t": ready_t, "joined": joined_t is not None, "joined_t": joined_t,
            "rejoins": a.get("rejoins", 0),  # CS2 restarts into the server (coach.rejoin)
            "offline_t": a.get("offline_t")}  # when it moved to its offline version (coach.offline)


def rows(drill: str, sid: str, dest: Path | None = None) -> list[dict]:
    """The plugin's result lines of session `sid`."""
    try:
        text = ((dest or folder(drill)) / "results.jsonl").read_text()
    except OSError:
        return []
    out = []
    for ln in text.splitlines():
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict) and r.get("session") == sid:
            out.append(r)
    return out


def played(rs: list[dict], ev: dict) -> bool:
    """A rep that did more than time out, and keys pressed on the map when the key log runs. The
    timings drill ran itself idle through all 18 runs on timeouts, said complete and passed with
    0 active minutes (kuhy, 2026-12-17: "I just passed lurk and rotate timings though I did not play it").
    A timings run he never moved in (no_move) is no play either."""
    return any(not str(r.get("result")).startswith(("None", "timeout", "no_move")) for r in rs) and (ev["active_min"] > 0 or not ev["inputs"])


def rep_windows(drill: str | None, rs: list[dict]) -> list[tuple[float, float]]:
    """When his reps ran (live_shots drills only; else none): a shot outside is no rep's."""
    if not (d := DRILLS.get(str(drill))) or not d.live_shots:
        return []
    return [(r["t"] - r["secs"] - 0.2, r["t"] + 0.2) for r in rs
            if isinstance(r.get("t"), (int, float)) and isinstance(r.get("secs"), (int, float))]


def evidence(drill: str, ev: dict, sid: str, wins: list[tuple[float, float]], metric: str,
             clicks: list[tuple[float, str, str]] | None = None) -> None:
    """coach.practice evidence for a server session, in place: score, lines, detail. A session
    the plugin calls complete meets the drill's own requirement, whatever the minutes, if he
    played it (played()); a clock drill's only in a self-test (review 1797520807: the
    utility drill said complete after 2 of its 15 minutes and logged verified). A live_shots drill counts only shots inside its reps (`clicks`: his
    mouse on the map); the rest are "idle_shots" (pick 1797509004-2: 5 shots while loading).
    A drill's gate() can still fail it: "ok_reps" false, "why" (timings: "no arrivals")."""
    rs = [r for r in rows(drill, sid) if r.get("event") != "ready"]  # its plugin up (coach.pluginready): no rep
    if DRILLS[drill].live_shots and clicks is not None:
        reps = rep_windows(drill, rs)
        live = sum(kind == "b+" and code == "1" and any(a <= t <= b for a, b in reps) for t, kind, code in clicks)
        ev["shots"], ev["idle_shots"] = live, ev["shots"] - live
        ev["ok_shots"] = live >= ev["need_shots"]
        ev["verified"] = ev["seen_map"] and ev["ok_time"] and ev["ok_shots"]
    g = DRILLS[drill].score(rs, wins)
    ev["score"], ev["log_lines"], ev["log"] = g.get(metric), len(rs), g
    ev["ask_score"] = not rs
    if (s := _ready(drill, name="session.json")).get("id") == sid and "plan" in s:
        ev["plan"] = s["plan"]   # which spots it took (review 1797593309: the whole 94-lineup file)
    if g["complete"] and played(rs, ev) and (not DRILLS[drill].clock or any(r.get("test") for r in rs)):
        ev["ok_time"] = True
        ev["verified"] = ev["seen_map"] and ev["ok_shots"]
    if gate := DRILLS[drill].gate:
        why = gate(g)
        ev["ok_reps"] = why is None
        if why:
            ev["why"], ev["verified"] = why, False


def started(drill: str, sid: str, dest: Path | None = None) -> bool:
    """The plugin started session `sid`'s first rep (its clock.json)."""
    try:
        c = json.loads(((dest or folder(drill)) / "clock.json").read_text())
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(c, dict) and c.get("session") == sid and c.get("started") is not None
