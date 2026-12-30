"""Data behind the web GUI: the state snapshot, health checks and tracker edits.

The server (coach.gui) only routes; everything that reads or writes files lives here.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import date
from pathlib import Path

from coach import calloutquiz, changes, drillplan, history, lockdays, matchfetch, phoneminutes, phonereview, practice, clipstatus, rmask, rmgun, rmnow, roundclips, roundguide, roundrepeat, roundreview, sessionreview, steamlogin
from coach.paths import DEMOS, MATCHES, REPORTS, ROOT, library_folders
from coach.report import INPUT_TARGETS, TARGETS

DRILLS = ROOT / "drills" / "drills.json"
DATA = ROOT / "data" / "tracker.json"
INPUT_REPORTS = REPORTS / "inputs"
UNITS = ("cs2-coach-inputrec.service", "cs2-coach-ingest.path", "cs2-coach-report.timer")
# gatelock's log of Claude test runs that made a lock step back (tools/peekserver/release.py)
# a sanity bound on one round's review: the app counts only active time, no cap (kuhy, 2026-12-19:
# "why the cap? ... I might open this page and go away completely, that's useless")
REVIEW_MAX_S = 3 * 3600
RELEASES = Path.home() / ".local" / "share" / "gatelock" / "agent_releases.jsonl"


class BadRequest(ValueError):
    """The client sent something the tracker cannot store."""


def load_tracker() -> dict:
    t = json.loads(DATA.read_text()) if DATA.exists() else {}
    t.setdefault("sessions", [])
    t.setdefault("ratings", [])
    t.setdefault("settings", {})
    return t


def save_tracker(t: dict) -> None:
    DATA.parent.mkdir(exist_ok=True)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(t, indent=1))
    tmp.replace(DATA)


def _jsons(folder: Path) -> list[dict]:
    if not folder.exists():
        return []
    out = []
    for p in sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime):
        try:
            out.append(json.loads(p.read_text()) | {"_mtime": p.stat().st_mtime, "_id": p.stem})
        except (OSError, json.JSONDecodeError):
            continue
    return out


def _day(ts: float) -> str:
    return date.fromtimestamp(ts).isoformat()


def plan() -> dict:
    p = drillplan.read(DRILLS)
    s = load_tracker()["settings"]
    if s.get("start_date"):
        p["start_date"] = s["start_date"]
    if s.get("week_drills_h"):  # the drill hours he set for a plan week (week card; coach.weekhours)
        p["week_drills_h"] = dict(s["week_drills_h"])
    return p


def state() -> dict:
    p, t, inputs = rmgun.how(plan()), load_tracker(), _jsons(INPUT_REPORTS)  # spray: the rung to do
    # Sessions are only added by practice.finish(), after the game verified them.
    logged = [s | {"_i": i} for i, s in enumerate(t["sessions"])]
    matches = _jsons(MATCHES)
    for m in matches:  # when it was played (the demo's mtime), not when it was analyzed
        dem = DEMOS / f"{m['_id']}.dem"
        m["_played"] = dem.stat().st_mtime if dem.exists() else m["_mtime"]
        m["_date"] = _day(m["_played"])
        for f in m.get("flagged_rounds") or []:  # what to stop at and ask while he watches it
            f["guide"] = roundguide.guide(m, f)
            f["clip"] = roundclips.clip_url(m["_id"], f)  # his POV mkv of the moment, or None
            if not f["clip"]:  # why not yet, when it was tried last, or how far it is now (coach.clipstatus)
                f["clip_status"] = clipstatus.text(m["_id"], dem.is_file())
                if prog := clipstatus.progress(m["_id"]):
                    f["clip_progress"] = prog
    matches.sort(key=lambda m: m["_played"])
    roundrepeat.mark(matches, t.get("reviews", []))  # a kind he reads right: "Same as round X?" first
    return {
        "plan": p,
        "sessions": sorted(logged, key=lambda s: s["date"]),
        "active": rmnow.live(practice.live(), p),  # spray: its rung as one big line (coach.rmnow)
        "ratings": [r | {"_i": i} for i, r in enumerate(t["ratings"])],
        "matches": matches,
        "inputs": [i | {"_date": _day(i["_mtime"])} for i in inputs],
        "targets": {
            "match": {k: {"target": v[0], "higher": v[1], "label": v[2]} for k, v in TARGETS.items()},
            "input": {k: {"target": v[0], "higher": v[1], "label": v[2]} for k, v in INPUT_TARGETS.items()},
        },
        "today": date.today().isoformat(),
        "reviews": sessionreview.load(),
        "resume": history.resumable(date.today().isoformat()),  # drills whose last session today crashed
        "match_reviews": t.get("reviews", []),  # the rounds he reviewed (apply "review")
        "played": history.played(),  # plan day -> drill -> active minutes its sessions paid (coach.today)
        "lock": lockdays.days() or [],  # what the lock still wants today and the 6 days after
        "changes": changes.state(),  # each drill's changes since he last played it, to rate (coach.changes)
        "rung_ask": rmask.pending(),  # a verified spray session's rung, asked however it ended (coach.rmask)
    }


def _unit_active(unit: str) -> bool:
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.stdout.strip() == "active"


def _cs2_install() -> dict:
    for lib in library_folders():
        acf = lib / "steamapps" / "appmanifest_730.acf"
        if not acf.exists():
            continue
        text = acf.read_text(errors="replace")

        def num(key: str) -> int:
            m = re.search(rf'"{key}"\s+"(\d+)"', text)
            return int(m.group(1)) if m else 0

        flags, total, done = num("StateFlags"), num("BytesToDownload"), num("BytesDownloaded")
        staging = lib / "steamapps" / "downloading" / "730"
        if not done and staging.is_dir():  # Steam fills the manifest counter in late; measure the staging dir
            done = sum(f.stat().st_blocks * 512 for f in staging.rglob("*") if f.is_file())
        ready = flags == 4
        return {"present": True, "ready": ready, "pct": 100.0 if ready else min(99.9, round(100 * done / total, 1)) if total else 0.0}
    return {"present": False, "ready": False, "pct": 0.0}


def agent_releases(n: int = 5) -> dict:
    """The last n rows of gatelock's agent release log, oldest first; active: the newest
    row starts a release (a lock steps back for a Claude test right now)."""
    try:
        lines = RELEASES.read_text().splitlines()[-n:]
    except OSError:
        lines = []
    rows = []
    for ln in lines:
        try:
            rows.append(json.loads(ln))
        except ValueError:
            continue
    return {"active": bool(rows) and rows[-1].get("event") == "start", "recent": rows}


def health() -> dict:
    newest = max((p.stat().st_mtime for p in MATCHES.glob("*.json")), default=None) if MATCHES.exists() else None
    return {
        "cs2": _cs2_install(),
        "units": {u: _unit_active(u) for u in UNITS},
        "demos": len(list(DEMOS.glob("*.dem"))) if DEMOS.exists() else 0,
        "last_match": newest,
        "releases": agent_releases(),
        # the match demo login: the GUI offers it when missing/expired
        "steam": matchfetch.status() | {"login": steamlogin.state()},
        "now": time.time(),
    }


def _iso(v: object) -> str:
    if v in (None, ""):
        return date.today().isoformat()
    try:
        return date.fromisoformat(str(v)).isoformat()
    except ValueError as e:
        raise BadRequest("date") from e


def _num(v: object, lo: float, hi: float) -> float:
    try:
        x = float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError) as e:
        raise BadRequest("value") from e
    if not lo <= x <= hi:
        raise BadRequest("range")
    return x


def apply(action: str, body: dict) -> None:
    """Change the tracker or the drill session. Raises BadRequest for bad input,
    practice.PracticeError when the game state refuses it, KeyError for an unknown action."""
    if rmask.apply(action, body):  # the spray rung asked (coach.rmask); its drill's start waits for it
        return
    if action == "start":
        practice.start(str(body.get("drill", "")), str(body["day"]) if body.get("day") else None)
        return
    if action == "finish":
        v = body.get("value")
        practice.finish(None if v in (None, "") else _num(v, -1e6, 1e6))
        return
    if action == "abort":
        practice.abort(his=True)
        return
    if action == "clip_now":  # "record this round's view now" (coach.clipstatus)
        try:
            clipstatus.record_now(str(body.get("match", "")))
        except clipstatus.Refused as e:
            raise BadRequest(str(e)) from e
        return
    if action == "steam_login":  # 'Connect Steam for match demos': account + password, or a QR code
        steamlogin.start_login(str(body.get("account") or ""), str(body.get("password") or ""))
        return
    if action == "steam_code":  # the Steam Guard code Steam mailed him
        if not steamlogin.submit_code(str(body.get("code") or "")):
            raise BadRequest("no login waits for a code")
        return
    if action == "steam_cancel":
        steamlogin.cancel()
        return
    if action == "change_rating":  # his neutral/up/down of a change since he last played (a down reverts it)
        try:
            changes.rate(str(body.get("sha", "")), str(body.get("rating", "")), str(body.get("note") or ""))
        except ValueError as e:
            raise BadRequest(str(e)) from e
        return
    if action == "suggestion":  # his pick for one of Claude's drill changes (coach.sessionreview)
        try:
            sessionreview.decide(str(body.get("id", "")), str(body.get("choice", "")), str(body.get("note") or ""))
        except ValueError as e:
            raise BadRequest(str(e)) from e
        return
    if action == "callout":  # one answer in the callouts trainer (coach.calloutquiz)
        try:
            calloutquiz.answer(body)
        except ValueError as e:
            raise BadRequest(str(e)) from e
        return
    if action == "phone":  # one answer in a phone drill: its time pays the lock (coach.phoneminutes)
        try:
            phoneminutes.answers(body)
        except ValueError as e:
            raise BadRequest(str(e)) from e
        return
    if action == "rung":  # the spray ladder's highest rung he cleared, asked once (coach.rmnow)
        return rmnow.set_rung(plan(), int(_num(body.get("value"), 0, 180)))
    t = load_tracker()
    if action == "rating":
        row = {"date": _iso(body.get("date")), "rating": int(_num(body.get("rating"), 0, 40000))}
        if row not in t["ratings"]:  # the phone resends what it queued offline: never twice
            t["ratings"].append(row)
        t["ratings"].sort(key=lambda r: r["date"])
    elif action == "delete":
        key = {"session": "sessions", "rating": "ratings"}.get(body.get("kind"))
        if key is None:
            raise BadRequest("kind")
        i = int(_num(body.get("index"), 0, len(t[key]) - 1)) if t[key] else -1
        if i < 0:
            raise BadRequest("index")
        t[key].pop(i)
    elif action == "review":  # a match round he reviewed: the app's Rounds tab, the week's review hours
        match, note = str(body.get("match") or ""), str(body.get("note") or "").strip()
        if not match or not note:
            raise BadRequest("match and note")
        uid = str(body.get("uid") or "")[:64]  # the phone's own id for a review it queued offline
        if uid and any(r.get("uid") == uid for r in t.get("reviews", [])):
            return  # already counted (the first send arrived, its answer did not): its seconds are paid once
        rid = roundreview.stamp(t.setdefault("reviews", []))
        t["reviews"].append({
            "date": _iso(body.get("date")), "match": match, "tick": int(_num(body.get("tick"), 0, 1e9)),
            "round": int(_num(body.get("round"), 0, 99)), "note": note[:2000],
            # the seconds he was active on its page (the app's review_clock.dart)
            "seconds": min(REVIEW_MAX_S, int(_num(body.get("seconds"), 0, 1e7))),
            # his pick per guide question next to the demo's; Claude's read of it all (coach.roundreview)
            "id": rid, "answers": roundreview.answers(body.get("answers")),
            # read on the phone already (coach.phonereview): kept; only its drill ideas are made here
            "feedback": (read := phonereview.from_phone(body.get("feedback"), body.get("read_by")))
            or {"status": "pending"},
            **({"uid": uid} if uid else {})})
        save_tracker(t)
        if not roundreview.queue(rid) and read is None:  # in the background: the request never waits for Claude
            t["reviews"][-1]["feedback"] = {"status": "failed"}
            save_tracker(t)
        return
    elif action == "settings":
        if "start_date" in body:
            t["settings"]["start_date"] = _iso(body["start_date"])
        if "week" in body:  # this plan week's drill hours (kuhy, 2026-12-19: "6 or maybe 9 hrs"); None: the plan's
            weeks, h = t["settings"].setdefault("week_drills_h", {}), body.get("week_drills_h")
            if h is None:
                weeks.pop(_iso(body["week"]), None)
            else:
                # from today on: the days behind him keep what they asked (weekhours.shares)
                weeks[_iso(body["week"])] = {"h": _num(h, 1, 40), "from": date.today().isoformat()}
    elif action == "ingest":
        subprocess.Popen(["systemctl", "--user", "start", "--no-block", "cs2-coach-ingest.service"])
        return
    else:
        raise KeyError(action)
    save_tracker(t)
