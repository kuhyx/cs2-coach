"""A lineups session that crashed goes on where it stopped (review 1797683317: it crashed at 863 s
with spot 5 one blind land from passing and 7 of 12 spots untouched; the new session planned
afresh and threw that away). A port of the crosshair drill's crash resume (3e7402f) to NadeDrill.

Every real session's plan (nadedrill.session()'s body) is kept beside the plugin's state as
plan_<map>.json with its day (save()). The plugin keeps where it is after every row in state.json
(DrillCore Keep.cs: spot, level, help step, blind lands in a row, the retest queue, the counts).
When coach.history.resume says the drill's last session today crashed on this map (its
"start_spot"), carry() hands the new session the crashed one's plan as it was, in its order, with
"resume_of" (its session id): the plugin takes the crashed session's state back (Resume.cs) and
says "RESUMED: spot 5, 1 more blind land to pass". Only within RESUME_S of its last row, only the
plan the state belongs to (every row of it names the plan's lineup at its spot); else a fresh plan.
The plugin's row {"event": "resumed", "of"} has coach.nadefresh.score count both sessions' rows
as one (before()). A lineup swapped out since does not come back with it (fit()). The crashed record in the history becomes "resumed" ("resumed_by": the new session's start), so
the app offers no Resume for it again; its active minutes still count for the day (history.played).
"""
from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

RESUME_S = 30 * 60   # the crashed session's last row at most this long ago


def plan_file(mp: str, folder: Path) -> Path:
    return folder / f"plan_{mp}.json"


def save(mp: str, body: dict, folder: Path, day: str | None = None) -> None:
    """Keep the session's plan for `mp` (one a map, the day's last)."""
    folder.mkdir(parents=True, exist_ok=True)
    plan_file(mp, folder).write_text(json.dumps({"day": day or date.today().isoformat(), "body": body}))


def _read(f: Path) -> dict:
    try:
        r = json.loads(f.read_text())
    except (OSError, ValueError):
        return {}
    return r if isinstance(r, dict) else {}


def _rows(folder: Path, sid: str) -> list[dict]:
    try:
        lines = (folder / "results.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for ln in lines:
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("session") == sid:
            out.append(r)
    return out


def carry(mp: str, folder: Path, now: float | None = None, day: str | None = None) -> dict | None:
    """The crashed session's plan with "resume_of", or None (no state for `mp`, another day's plan,
    its last row over RESUME_S ago, a row of it off the plan, or it ended)."""
    sid = _read(folder / "state.json").get("session")
    plan = _read(plan_file(mp, folder))
    body, spots = plan.get("body"), (plan.get("body") or {}).get("spots")
    if not isinstance(sid, str) or not sid.endswith("-" + mp) or plan.get("day") != (day or date.today().isoformat()) \
            or not isinstance(body, dict) or not isinstance(spots, list):
        return None
    rows = _rows(folder, sid)
    reps = [r for r in rows if isinstance(r.get("spot"), int)]
    fits = all(0 < r["spot"] <= len(spots) and spots[r["spot"] - 1].get("label") == r.get("label") for r in reps)
    last = max((r.get("t") or 0 for r in rows), default=0)
    if not reps or not fits or (now or time.time()) - last > RESUME_S or any(r.get("event") in ("complete", "timeup") for r in rows):
        return None
    _mark(sid)
    return body | {"resume_of": sid}


def fit(body: dict, mp: str) -> dict:
    """The crashed plan `body` as its throws left it (review 1798457114): a lineup swapped out since for another way
    to its landing (coach.nadefragile) is "gone" (0-based, coach.skipped.drop's: the order stays for the plugin's
    state), a mark moved to a safer aim stays there ("safe_off"), and one no longer safer goes back to the book."""
    from coach import nadedrill, nadefragile, nadeplan, skipped   # nadeplan imports nadedrill
    rows, spots = nadeplan.past_rows(mp), body.get("spots") or []
    if not spots or not nadefragile.lineups(rows):
        return body
    book = [s for s in skipped.read("NadeDrill", mp, nadedrill.spot_file(mp)) if s.get("source") == "book"]
    away, tol = nadefragile.swaps(rows, book), nadefragile.tols(rows)
    at = [i for i, s in enumerate(spots) if s.get("label") in away]
    return body | {"spots": [{k: v for k, v in s.items() if k != "safe_off"} | tol.get(s.get("label"), {}) for s in spots]} \
        | ({"gone": at} if at else {})


def _mark(sid: str) -> None:
    """The crashed record of session `sid` is "resumed" now (coach.history.rewrite)."""
    from coach import history   # history imports serverdrills, which imports nadefresh and this
    for r in reversed(history.load()):
        if r.get("server") == sid and r.get("why") == "crashed":
            history.rewrite(r | {"why": "resumed", "resumed_by": round(time.time(), 1)})
            return


def before(sid: str) -> tuple[list[dict], list[tuple[float, float]]]:
    """The crashed session `sid`'s rows and its windows on the map, from its history record."""
    from coach import history
    for r in reversed(history.load()):
        if r.get("server") == sid:
            wins = [(float(w[0]), float(w[1])) for w in (r.get("evidence") or {}).get("wins") or [] if isinstance(w, list) and len(w) == 2]
            return [x for x in r.get("rows") or [] if isinstance(x, dict)], wins
    return [], []
