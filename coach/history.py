"""Every practice session, however it ended, in data/history.jsonl (kuhy: all training is
recorded and reviewed). The tracker keeps only verified, scored sessions; a dropped, stale or
unverified one left no trace before. One line per session end:

  {"drill", "date", "for" (the plan day played ahead for, else null), "started", "ended", "why",
   "map", "server", "minutes", "lead_of" (a lead-in: the drill it leads into),
   "evidence": {...}, "rows": [the plugin's rep lines, server drills only]}

"rules": the official deathmatch's rule report (coach.dmdrill.judge); "moving_at": where he fired
his moving first shots in it (coach.dmspots, for coach.strafeseed); "warmup": the flow just before
a DM (coach.dmwarmup.pairing, review 1797522104).
why: "logged" (scored into the tracker), "match", "partial" (finished short: its minutes paid
the lock, no drill logged), "dropped" (abort: the player, the lock or
the GUI), "no_queue" (a DM dropped in the menu, never queued), "no_server" / "no_join" /
"quit_before_map" (a server drill dropped before he was on its map: its server never came up, it
was up but he never joined, or he joined and left before CS2 showed the map; evidence
"server_ready", "ready_t", "joined", "joined_t", review 1797519256; "rejoins": the CS2 restarts into
the server before it, coach.rejoin; "offline_t": when it moved on to its offline version,
coach.offline), "no_plugin" (on the drill map, unverified, its plugin never ran: coach.pluginready;
its minutes still paid the lock), "stale_plugin" (unverified, the server ran an old build of its plugin:
coach.pluginbuild), "crashed" (a server drill he had
left before it ended, unverified: a crash or a disconnect; no skipped day, and resume() offers
the rest), "resumed" (a crashed lineups session the next one went on in, coach.naderesume:
"resumed_by"), "stale" (past MAX_SESSION), "left_cs2" (a ▶ match off its map, CS2 not in front for 5 min,
coach.matchfocus: "off_focus_s"), "no_queue" / "long_queue" (a ▶ match with no search seen in 6 min,
or still searching at 15 min, coach.matchqueue: "queue_state"); a ▶ match "dropped" off its map is
tagged no_queue, long_queue or left_cs2 (coach.matchnoshow), idle on it "no_input" or "no_key_log"
(coach.matchidle). coach.review reads it.

A DM start that never reached the map and ended within RETRY_S writes no line (review
1797514568: five such drops, 6 to 75 s, before one real session): it is a queue retry, kept in
RETRIES next to the history until the day's next DM line, which carries them as
"queue_retries" (how many) and "queue_retry_s" (their seconds).

Each DM start off the map says how the coach's queue stood as he left (coach.dmqueue.state,
review 1797520982: four drops 26 to 75 s and no telling a failed queue from his quit): a
"no_queue" line has "queue_state", the retries "queue_retry_states" ({state: how many}); "none":
no queue ran for it. The log says it too.
"""
from __future__ import annotations

import fcntl
import json
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from coach import dmqueue, dmwarmup, matchidle, matchnoshow, rmask, serverdrills, spraydrill
from coach.paths import ROOT

HISTORY = ROOT / "data" / "history.jsonl"
KEEP = ("elapsed_s", "on_map_min", "active_min", "need_min", "shots", "need_shots", "kills", "hs",
        "seen_map", "ok_time", "ok_shots", "verified", "score", "log_lines", "rules", "wins", "idle_shots", "idle_by", "idle_line", "idle_flag",
        "ok_reps", "why", "countable", "server_ready", "ready_t", "joined", "joined_t", "rejoins",
        "offline_t", "no_plugin", "stale_plugin", "deaths_t", "plan", "kills_t", "guns_t", "moving_at",
        "credited_min", "open_min", "shots_of", "clicks", "off_ladder_min", "paused_min", "paused_by", "idle_s")  # a complete session short of its minutes (coach.serverplay.short)
RETRY_S = 120   # a DM start off the map shorter than this: a queue retry, no line
RETRIES = "dm_retries.json"
OFF_MAP = ("no_server", "no_join", "quit_before_map")  # a server drill dropped before its map, by why
log = logging.getLogger(__name__)


def record(active: Path, why: str, evidence: Callable[[dict], dict]) -> dict | None:
    """Append the session in `active` (if any) with how it ended; the line written (None: no
    session, or a queue retry). Never raises: a session end must not fail because its record could not be written."""
    try:
        a = json.loads(active.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    try:
        ev = a.get("evidence") if a.get("stage") == "score" else evidence(a)
    except Exception:  # noqa: BLE001  (a broken evidence still gets the session recorded)
        log.exception("history: no evidence for %s", a.get("drill"))
        ev = None
    sid, drill = a.get("server"), a.get("drill")
    q = _queue(a) if drill == "dm" and ev and ev.get("seen_map") is False else None
    if (secs := _retry_s(drill, ev)) is not None:
        log.info("history: DM queue retry, %.0f s in the menu, queue %s", secs, q)
        _retried(a.get("date"), secs, q or "none")
        return None
    if why == "dropped" and q:
        why = "no_queue"  # ended in the menu: never queued (not: left a game)
    elif why == "dropped" and drill == "match" and ev and ev.get("seen_map") is False:  # coach.matchnoshow
        why = matchnoshow.kind({"drill": drill, "evidence": ev} | {k: a[k] for k in ("off_focus_s", "queue_state") if k in a}) or why
    elif why == "dropped" and (idle := matchidle.kind(drill, ev)):
        why = idle  # no_input or no_key_log
    elif why in ("dropped", "partial") and ev and ev.get("no_plugin") and not ev.get("verified"):
        why = "no_plugin"  # on the map, the drill's plugin never ran (coach.pluginready): not his attempt
    elif why in ("dropped", "partial") and ev and ev.get("stale_plugin") and not ev.get("verified"):
        why = "stale_plugin"  # its plugin an old build (coach.pluginbuild): not his attempt either
    elif why == "dropped" and ev and ev.get("seen_map") is False and "server_ready" in ev:
        why = "no_server" if not ev["server_ready"] else "quit_before_map" if ev.get("joined") else "no_join"
    elif why == "dropped" and sid and ev and ev.get("seen_map") and not ev.get("verified") \
            and not (ev.get("gsi") and ev.get("on_map")):
        why = "crashed"  # he was gone from the drill server before it ended (kuhy's 2026-12-17 Steam error)
    row = {"drill": drill, "date": a.get("date"), "for": a.get("for"), "started": a.get("started"), "ended": round(time.time(), 1),
           "why": why, "map": a.get("map") or a.get("mode"), "server": sid, "minutes": a.get("minutes"),
           "evidence": {k: ev[k] for k in KEEP if k in ev} if ev else None,
           "rows": serverdrills.rows(drill, sid) if sid and serverdrills.get(drill) else []}
    if drill == "dm" and row["evidence"] is not None:  # the flow before it, if any (coach.dmwarmup)
        row["evidence"]["warmup"] = dmwarmup.pairing(load(), a.get("started"))
    if drill == "flow" and row["evidence"] is not None:  # raw clean % and sync % beside its score (dmwarmup.facts)
        row["evidence"] |= dmwarmup.facts((ev or {}).get("log"))
    if q:
        row["queue_state"] = q
        log.info("history: DM off the map (%s), queue %s", why, q)
    elif drill == "match" and a.get("queue_state"):
        row["queue_state"] = a["queue_state"]  # a ▶ match's queue as CS2's GO button last showed it (coach.matchqueue)
    if a.get("off_focus_s"):
        row["off_focus_s"] = a["off_focus_s"]  # a ▶ match he left CS2 for (coach.matchfocus)
    if isinstance(then := a.get("then"), list) and then:
        row["lead_of"] = then[0]  # a lead-in: its minutes count for the drill after it (played)
    if drill == "dm" and (r := _pending()).get("date") == a.get("date") and r.get("n"):
        row |= {"queue_retries": r["n"], "queue_retry_s": r.get("s")} | ({"queue_retry_states": r["q"]} if r.get("q") else {})
    try:
        with locked(), HISTORY.open("a") as f:  # never while rewrite() writes the file again
            f.write(json.dumps(row, separators=(",", ":")) + "\n")
        if drill == "dm":
            HISTORY.with_name(RETRIES).unlink(missing_ok=True)  # taken (or another day's)
    except OSError:
        log.exception("history: cannot write %s", HISTORY)
    rmask.keep(a, ev, why)  # a verified spray session that saved no rung asks for it (coach.rmask)
    return row


@contextmanager
def locked() -> Iterator[None]:
    """data/history.lock held (flock, as coach.ledger's): an append (record) and a rewrite never
    cross, so a session line appended while the file is written again is not lost."""
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    with open(HISTORY.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def rewrite(rec: dict) -> bool:
    """Session `rec`'s line (same drill and start) written again as `rec` (coach.dmdemoread's demos):
    under locked(), the file read again, a temp file, then os.replace; False: no such line."""
    with locked():
        try:
            lines = HISTORY.read_text().splitlines()
        except OSError:
            return False
        for i, line in enumerate(lines):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("started") == rec.get("started") and r.get("drill") == rec.get("drill"):
                lines[i] = json.dumps(rec, separators=(",", ":"))
                tmp = HISTORY.with_suffix(".tmp")
                tmp.write_text("\n".join(lines) + "\n")
                tmp.replace(HISTORY)
                return True
    return False


def _retry_s(drill: object, ev: dict | None) -> float | None:
    """A queue retry's seconds: a DM start that never reached the map, ended within RETRY_S."""
    e = (ev or {}).get("elapsed_s")
    if drill == "dm" and ev and ev.get("seen_map") is False and isinstance(e, (int, float)) and e < RETRY_S:
        return float(e)
    return None


def _queue(a: dict) -> str:
    """How the coach's DM queue stood for this session (coach.dmqueue.state): 'queued' (searching:
    he left), 'trying' (still clicking), 'timeout' / 'aspect' / 'error' (it failed), 'none'."""
    started = a.get("started")
    return (dmqueue.state(float(started)) if isinstance(started, (int, float)) else None) or "none"


def _pending() -> dict:
    """The queue retries not yet on a DM line: {"date", "n", "s"} ({}: none)."""
    try:
        r = json.loads(HISTORY.with_name(RETRIES).read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return r if isinstance(r, dict) else {}


def _retried(day: object, secs: float, q: str) -> None:
    """One more queue retry today, with its queue state (another day's are dropped)."""
    r = _pending()
    r = r if r.get("date") == day else {"date": day, "n": 0, "s": 0}
    r["n"], r["s"] = int(r.get("n") or 0) + 1, round(float(r.get("s") or 0) + secs)
    qs = q0 if isinstance(q0 := r.get("q"), dict) else {}
    r["q"] = qs | {q: int(qs.get(q) or 0) + 1}
    try:
        HISTORY.parent.mkdir(parents=True, exist_ok=True)
        HISTORY.with_name(RETRIES).write_text(json.dumps(r))
    except OSError:
        log.exception("history: cannot write %s", RETRIES)


def played(path: Path | None = None) -> dict[str, dict[str, int]]:
    """plan day -> drill -> the minutes its sessions paid the lock: each countable session's active
    minutes (coach.practice evidence, what coach.ledger credits), however it ended: short, logged,
    dropped, crashed. One count everywhere (kuhy, 2026-12-18: "minutes and time should ALWAYS be
    counted EVERYWHERE the SAME WAY ... use THE SAME EXACT LOGIC EVERYWHERE"): a logged session
    counted its minutes in full here (805d89d) while the lock and the live bar counted active ones.
    A lead-in's minutes count for the drill it leads into ("lead_of"): its day is that drill's."""
    out: dict[str, dict[str, int]] = {}
    for r in load(path):
        ev = r.get("evidence") or {}
        # a row from before "countable" (2026-12-17): verified, as coach.session_end credits it
        if ev.get("countable", ev.get("verified")) and (day := r.get("for") or r.get("date")):
            mins, drill = out.setdefault(str(day), {}), str(r.get("lead_of") or r.get("drill"))
            mins[drill] = mins.get(drill, 0) + int(ev.get("active_min") or 0)
    return out


def load(path: Path | None = None) -> list[dict]:
    """Every recorded session, oldest first (bad lines skipped)."""
    try:
        text = (path or HISTORY).read_text()
    except OSError:
        return []
    out = []
    for ln in text.splitlines():
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _crashed(drill: str, day: str, path: Path | None = None) -> dict | None:
    """The drill's last session today, if it crashed."""
    mine = [r for r in load(path) if r.get("drill") == drill and r.get("date") == day]
    return mine[-1] if mine and mine[-1].get("why") == "crashed" else None


def resume(drill: str, mp: str | None, day: str, path: Path | None = None) -> dict:
    """Session opts for a new session of `drill`: after a crash today, on the same map, its last
    spot (start_spot); else none. Its minutes are the day's left, as for any session: the crashed
    one's active minutes are in played() like every other's. Spray: today's unverified sessions'
    sprays and spot, dropped too (spraydrill.carry, idea 1797521996-5)."""
    if drill == "spray":
        return spraydrill.carry(load(path), mp, day)
    r = _crashed(drill, day, path)
    spots = [x["spot"] for x in (r or {}).get("rows") or [] if isinstance(x.get("spot"), int)]
    return {"start_spot": spots[-1]} if spots and r and r.get("map") == mp else {}


def cleared_maps(drill: str, day: str, path: Path | None = None) -> list[str]:
    """The maps whose session of `drill` for plan day `day` ended with every spot cleared (its
    plugin's "complete" line): coach.practice starts the drill again on another one."""
    return sorted({str(r.get("map")) for r in load(path) if r.get("drill") == drill and (r.get("for") or r.get("date")) == day
                   and any(isinstance(x, dict) and x.get("event") == "complete" for x in r.get("rows") or [])})


def resumable(day: str, path: Path | None = None) -> list[str]:
    """The drills whose last session today crashed (the app's Resume)."""
    return sorted({str(d) for r in load(path) if r.get("date") == day and _crashed(str(d := r.get("drill")), day, path)})
