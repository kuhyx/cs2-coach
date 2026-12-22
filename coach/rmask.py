"""The rung asked however a verified spray session ends (idea 1797797687-1).

Review 1797797687: the session was verified (33 of 32 minutes) but ended "dropped" (aborted at the
score prompt), so no rung was saved and any clear was lost. A logged session saves its rung through
the prompt (coach.session_end.finish) and a short one through coach.rmpartial (idea 1797789708-0);
every other end of a verified spray ladder session (dropped: the app's Abort, the lock or the GUI;
stale: past MAX_SESSION) now keeps one question in data/spray_rung_ask.json, written from
coach.history.record: "Highest rung cleared?" on the ladder's gun, its rungs and "none" as choices,
the measured one (coach.rmladder's walk) picked. The app shows it on Today (state "rung_ask") and
posts "spray_rung"; the answer goes to the gun's pointer (coach.rmgun.save). The app's next start
of the drill waits for it (PracticeError "rung"); the lock's own start (coach.session_cli) never.
A pointer saved after the question (a later session logged its rung) makes it moot: dropped.
"""
from __future__ import annotations

import json
import logging
import time

from coach import rmgun
from coach import rmladder as R
from coach.paths import ROOT

PENDING = ROOT / "data" / "spray_rung_ask.json"
SAVED = ("logged", "partial")  # these ends save the rung themselves
log = logging.getLogger(__name__)


def keep(a: dict, ev: dict | None, why: str) -> None:
    """Ask for the rung of the session `a` that ended `why` with evidence `ev`. Never raises."""
    if not ev or not ev.get("verified") or why in SAVED:
        return
    try:
        from coach import practice
        d = practice._drill(str(a.get("drill")))
        if d.get("metric") != "rungs_cleared":
            return
        base = rmgun.load(d)  # nothing was saved on this end: still the pointer it started from
        if R.current(base) is None:
            return  # all 180 cleared: nothing to ask
        lad = (ev.get("log") or {}).get("ladder") or base
        PENDING.parent.mkdir(parents=True, exist_ok=True)
        PENDING.write_text(json.dumps({"drill": d["id"], "date": a.get("date"), "started": a.get("started"),
                                       "ended": time.time(), "why": why, "minutes": ev.get("active_min"),
                                       "base": base, "ladder": {g: int(lad.get(g, base[g])) for g in base}}) + "\n")
    except Exception:  # a session end must not fail on its question
        log.exception("rmask: no rung question for %s", a.get("drill"))


def _load() -> dict | None:
    try:
        q = json.loads(PENDING.read_text())
    except (OSError, ValueError):
        return None
    if rmgun.PTR.exists() and rmgun.PTR.stat().st_mtime > q["ended"]:
        PENDING.unlink(missing_ok=True)  # a later session saved its rung: moot
        return None
    return q


def pending(q: dict | None = None) -> dict | None:
    """The question for the app (None: none asked): the gun's rungs from its pointer on, the
    value each gun-cleared count, "none" the pointer itself, the measured one initial."""
    if (q := q or _load()) is None:
        return None
    g = R.current(q["base"])
    lo = q["base"][g]
    choices = [{"value": c, "label": "none" if c == lo else R.label(R.at(g, c - 1))} for c in range(lo, R.PER + 1)]
    return {"drill": q["drill"], "date": q["date"], "why": q["why"], "minutes": q["minutes"],
            "question": "Highest rung cleared?", "gun": dict(R.GUNS)[g], "choices": choices,
            "initial": max(lo, min(R.PER, q["ladder"][g]))}


def answer(value: object) -> None:
    """Save his pick to the gun's pointer and drop the question."""
    from coach.gui_data import BadRequest
    if (q := _load()) is None:
        raise BadRequest("no rung asked")
    try:
        v = int(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError) as e:
        raise BadRequest("value") from e
    if v not in {c["value"] for c in pending(q)["choices"]}:  # type: ignore[index]
        raise BadRequest("value")
    cl = dict(q["ladder"]) | {R.current(q["base"]): v}
    rmgun.save({"metric": "rungs_cleared"}, {"log": {"ladder": cl}})
    PENDING.unlink(missing_ok=True)


def apply(action: str, body: dict) -> bool:
    """coach.gui_data.apply's part: True when `action` was the answer; the app's start of the
    drill asked about waits for it."""
    if action == "spray_rung":
        answer(body.get("value"))
        return True
    if action == "start" and (q := _load()) and str(body.get("drill", "")) == q["drill"]:
        from coach.launch import PracticeError  # late: coach.launch imports coach.history, which imports this
        raise PracticeError("rung")
    return False
