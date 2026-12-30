"""The minutes of the phone drills, paid to the lock (kuhy, 2026-12-29: "figure out a way to drill
them completely on the phone (without actually playing cs2) ... they should count towards activity lock").

The app sends every answer (POST /api/phone, queued on the phone while the coach is away):
{"drill", "right", "at": when he answered, "s": the seconds since the answer before
(or since he opened the drill), "uid"[, "for": the plan
day played ahead for]}. An answer pays that time (reading why the last one was wrong is
practice too), at most CAP_S and never time an
earlier answer already covered, so a phone left alone pays nothing more. GUESSES wrong in a
row stop the clock until a right one: tapping at random is no practice.

Whole minutes go to the lock as signed rows (coach.ledger) on the day he answered, and to the plan's
count (coach.history.played) under the plan day. The phone version of a planned drill counts as that
drill (VERSIONS), the phone-only drills (ONLY) as their own. They are never scored, so no gate passes on them.
"""
from __future__ import annotations

import contextlib
import json
import threading
import time
from datetime import date, datetime, timedelta

from coach import ledger
from coach.paths import ROOT

FILE = ROOT / "data" / "phone_minutes.json"
CAP_S = 20.0
GUESSES = 3
AHEAD_DAYS = 6  # coach.today.AHEAD_DAYS (that module imports history, which imports this one)
KEEP_UIDS = 500
ONLY = ("phone_economy", "phone_names", "phone_damage")
VERSIONS = ("smokes", "flashes", "strafe")
_lock = threading.Lock()  # the GUI server answers on threads


def load() -> dict:
    """{"last": the last answer's time, "wrong": wrong in a row, "uids", "secs": {key: s}, "paid": {key: min}};
    key = "<day answered>|<plan day>|<drill>"."""
    try:
        d = json.loads(FILE.read_text())
    except (OSError, ValueError):
        d = {}
    return {"last": 0.0, "wrong": 0, "uids": [], "secs": {}, "paid": {}} | (d if isinstance(d, dict) else {})


def _plan_day(want: object, day: date) -> str:
    """The plan day `want` (ISO) if it is one of the days after `day` the app offers, else `day`."""
    try:
        d = date.fromisoformat(str(want))
    except ValueError:
        return day.isoformat()
    return d.isoformat() if day < d <= day + timedelta(days=AHEAD_DAYS) else day.isoformat()


def _pay(key: str, minutes: int, paid: int, at: float) -> bool:
    """Sign the minutes of `key` not paid yet; False when they could not be signed (retried next answer)."""
    day, plan, drill = key.split("|")
    entry = f"phone:{key}:{minutes}"
    row = {"drill": drill, "phone": True, "minutes": 0, "active_min": minutes - paid, "session_min": minutes,
           "shots": 0, "map": "phone", "for": plan, "ended_at": int(at), "short": True}  # minutes only: no drill done
    return ledger.add(entry, "credit", day, row) or any(r.get("entry_id") == entry for r in ledger.signed())


def _note(drill: str, plan_day: str) -> None:
    from coach import catchup  # (imports history, which imports this module)
    catchup.note(drill, plan_day)


def answers(body: dict, now: float | None = None) -> dict:
    """One answer, or those the phone kept while the coach was away ({"answers": [...]}: a bad one is left out)."""
    if not isinstance(body.get("answers"), list):
        return answer(body, now)
    paid = 0.0
    for one in body["answers"]:
        with contextlib.suppress(ValueError):
            paid += answer(one if isinstance(one, dict) else {}, now)["paid_s"]
    return {"paid_s": paid}


def answer(body: dict, now: float | None = None) -> dict:
    """Count one answer; {"paid_s": what it paid}. ValueError for bad input."""
    now = time.time() if now is None else now
    drill, right, at, s = body.get("drill"), body.get("right"), body.get("at"), body.get("s")
    if drill not in ONLY + VERSIONS or not isinstance(right, bool):
        raise ValueError("a phone drill and right (true/false) needed")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (at, s)):
        raise ValueError("at and s (seconds) needed")
    at = min(float(at), now)
    uid = str(body.get("uid") or "")
    with _lock:
        d = load()
        if uid and uid in d["uids"]:
            return {"paid_s": 0.0}
        d["wrong"] = 0 if right else d["wrong"] + 1
        pays = max(0.0, min(float(s), CAP_S, at - d["last"])) if d["wrong"] < GUESSES else 0.0
        d["last"] = max(d["last"], at)
        d["uids"] = [*d["uids"], uid][-KEEP_UIDS:] if uid else d["uids"]
        day = datetime.fromtimestamp(at).date()
        key = f"{day.isoformat()}|{_plan_day(body.get('for'), day)}|{drill}"
        d["secs"][key] = d["secs"].get(key, 0.0) + pays
        minutes, paid = int(d["secs"][key] // 60), d["paid"].get(key, 0)
        if minutes > paid == 0:  # the day's first: as a start of the drill
            _note(drill, key.split("|")[1])
        if minutes > paid and _pay(key, minutes, paid, at):
            d["paid"][key] = minutes
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(FILE)
    return {"paid_s": pays}


def played() -> dict[str, dict[str, int]]:
    """Plan day -> drill -> the minutes the lock was paid, as coach.history.played counts sessions."""
    out: dict[str, dict[str, int]] = {}
    for key, minutes in load()["paid"].items():
        _, plan, drill = key.split("|")
        mins = out.setdefault(plan, {})
        mins[drill] = mins.get(drill, 0) + int(minutes)
    return out
