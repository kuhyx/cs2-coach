"""Ending a drill session: finish() logs it once verified; a short one pays the lock its minutes.

Split out of coach.practice (file size). The session state (ACTIVE, evidence(), _save_active)
stays there and is read through the module, so tests' patches on it apply; practice re-exports
`finish` and `credit` (as `_credit`).
"""
from __future__ import annotations

import time

from coach import gamelog, ledger, rmgun, rmpartial
from coach.launch import PracticeError


def credit(a: dict, ev: dict) -> None:
    """Signed ledger rows for the lock: the session's measured minutes once countable (on its map
    or mode, its min_shots fired; verified or still short), then top-ups."""
    from coach import practice as P
    had = a.get("credited_min", 0)
    got = ledger.credit(a, ev, had) if ev.get("countable", ev["verified"]) else None
    if got is not None and got != had:
        a["credited"], a["credited_min"] = a.get("credited") or time.time(), got
        P._save_active(a)


def learning(ev: dict) -> bool:
    """A lineups session whose every lineup was new to him: throws, but no test of his memory, so no score
    (coach.nadescore: landed_of_5 None, "countable" false). It was played in full all the same."""
    log = ev.get("log") or {}
    return log.get("countable") is False and bool(log.get("throws"))


def finish(value: object = None) -> dict:
    """Log the running session if verified. Self-scored drills need `value` once verified."""
    from coach import practice as P
    from coach.gui_data import BadRequest, load_tracker, save_tracker
    with P.LOCK:
        a = P._load_active()
        if not a:
            raise PracticeError("none")
        d = P._drill(a["drill"])
        ev = a["evidence"] if a.get("stage") == "score" else P.evidence(a)
        if not ev["verified"]:
            credit(a, ev)
            if not a.get("credited_min"):
                raise PracticeError("unverified", ev)
            rmpartial.save(d, ev, value)  # the spray ladder's rung, asked for and kept (coach.rmpartial)
            P._save_active(None, "partial")  # short: its minutes paid the lock, no drill logged
            return {"logged": None, "credited": a["credited_min"], "evidence": ev}
        credit(a, ev)
        score = ev["score"]
        learned = (ev.get("log") or {}).get("learned")
        if learned:  # lineup spots found this session count from the next one, scored or not
            gamelog.save_lineups(a.get("map") or "", learned)
        typed = bool(ev.get("ask_score", d.get("score", "self") == "self"))
        if typed:
            if value in (None, ""):
                a["stage"], a["evidence"] = "score", ev  # freeze the evidence, wait for the number
                P._save_active(a)
                raise PracticeError("score", ev)
            try:
                score = float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError) as e:
                raise BadRequest("value") from e
        if d.get("score") == "none":  # a match: the ledger rows are the record
            P._save_active(None, "match")
            return {"logged": None, "evidence": ev}
        if score is None and learning(ev):  # kuhy, 2026-12-28: 73 throws at 8 new smokes, "Too few shots to measure"
            score = 0  # no test landed; its "countable" false keeps it out of the gate (weekhours.gated)
        if score is None and (ev.get("log") or {}).get("ended"):  # its plugin is over and no rep was a scored one (all taps
            # of the opening): no more can come (kuhy, 2026-12-30: "I cannot click "Finish" ... even though I have 3/3 mins")
            P._save_active(None, "partial")
            return {"logged": None, "credited": a.get("credited_min"), "evidence": ev}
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
        rmgun.save(d, ev, score if typed else None)
        P._save_active(None, "logged")
        return {"logged": score, "evidence": ev}
