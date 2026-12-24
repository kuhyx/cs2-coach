"""Game minutes as Valve's match list has them (kuhy, 2026-12-18: "fill all those gaps").

The lock's game minutes are signed ledger rows of drill "match" (cs2-guard `_games`). The
coach credits them live from GSI (coach.practice: a ▶ match or an auto session), which misses
a match it never saw and can be fooled by what only looks like a ranked match (a demo of
his, a Competitive game he hosts with bots). Valve's game coordinator lists only real
matchmaking games (coach.matchfetch keeps that list: state "valve", "valve_seen"), so after
each fetch and analysis (coach.ingest) `settle` squares the ledger with it:

- a Valve match (from FROM on) whose demo was analyzed: its report's minutes less what live
  sessions in its window already paid are credited on the day it was played
  ("valve:<matchid>"), so a match played with the coach off still pays its game minutes;
- a live match session no Valve match covers is voided ("void:<its entry>", the lock
  subtracts its minutes): once a list fetched VOID_AFTER past its end reaches back before it.
A session overlapping a Valve match pays it live; the credit adds only what it missed.
Last, each match row of the history gets "valve": is it on that list (coach.matchvalve)? Rows that
paid 0 minutes too, which are no ledger entry; it moves no minutes.
"""
from __future__ import annotations

import json
from datetime import date, datetime

from coach import ledger, matchfetch, matchvalve
from coach.paths import MATCHES

FROM = date(2026, 12, 15)        # the first plan week (cs2-guard JUDGE_FROM)
BEFORE_S = 15 * 60               # a live session may start this long before Valve's matchtime...
AFTER_S = 10 * 60                # ...or until this long after its last round
DEFAULT_MIN = 60                 # a match with no report yet: assume it lasted this long
VOID_AFTER = 30 * 60             # a list fetched this long after a session's end judges it (GC lag)
MATCH = "match"


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts).date().isoformat()


def report_minutes(stem: str) -> int | None:
    """The analyzed length of the match whose demo is `stem` (Valve's url name, or the in-game
    download's longer name holding it), None before its analysis."""
    if not stem or not MATCHES.exists():
        return None
    for p in sorted(MATCHES.glob(f"*{stem}*.json")):
        try:
            m = json.loads(p.read_text()).get("minutes")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(m, int) and m > 0:
            return m
    return None


def sessions(rows: list[dict]) -> dict[str, dict]:
    """Live match sessions in signed rows: entry base -> {start, end, day, min, void}."""
    out: dict[str, dict] = {}
    voided = {r["detail"].get("voids") for r in rows if r.get("kind") == "void"}
    for r in rows:
        d, eid = r["detail"], str(r.get("entry_id") or "")
        if r.get("kind") != "credit" or d.get("drill") != MATCH or not eid.startswith("drill:"):
            continue
        base = ":".join(eid.split(":")[:4])
        s = out.setdefault(base, {"start": int(d.get("started_at") or 0), "end": 0, "day": r.get("day"),
                                  "min": 0, "void": base in voided})
        s["end"] = max(s["end"], int(d.get("ended_at") or 0))
        s["min"] += int(d.get("active_min") or 0)
    return out


def played(m: dict) -> tuple[float, float]:
    """When Valve match `m` was played: from its matchtime, for its report's minutes."""
    return m["time"], m["time"] + (report_minutes(m.get("demo") or "") or DEFAULT_MIN) * 60


def window(m: dict) -> tuple[float, float]:
    """The span a live session of Valve match `m` overlaps (a ▶ session may start long before,
    in the queue: overlap, not its start, ties it to the match)."""
    lo, hi = played(m)
    return lo - BEFORE_S, hi + AFTER_S


def _over(s: dict, lo: float, hi: float) -> bool:
    return s["start"] <= hi and s["end"] >= lo


def _running_start() -> float | None:
    try:
        a = json.loads(matchfetch.ACTIVE.read_text())
    except (OSError, ValueError):
        return None
    return float(a["started"]) if isinstance(a, dict) and a.get("drill") == MATCH and a.get("started") else None


def settle(now: float | None = None) -> dict:
    """Credit Valve's matches, void live sessions Valve never had, then say on each match row whether
    Valve lists it. Returns what it wrote ("stamped": rows whose "valve" changed, if any)."""
    st = matchfetch.load_state()
    valve = [m for m in (st.get("valve") or {}).values() if isinstance(m, dict) and m.get("time")]
    rows = ledger.signed()
    live = sessions(rows)
    running = _running_start()
    done: dict = {"credited": {}, "voided": []}
    for m in sorted(valve, key=lambda m: m["time"]):
        lo, hi = window(m)
        if date.fromtimestamp(m["time"]) < FROM or (running and running <= hi):
            continue  # a session still running may yet pay it: settle once it ended
        mins = report_minutes(m.get("demo") or "")
        if not mins:
            continue
        paid = sum(s["min"] for s in live.values() if _over(s, lo, hi) and not s["void"])
        if mins - paid <= 0:
            continue
        detail = {"drill": MATCH, "active_min": mins - paid, "minutes": mins, "session_min": mins,
                  "shots": 0, "map": "", "started_at": int(m["time"]), "ended_at": int(m["time"] + mins * 60),
                  "valve": str(m.get("matchid") or "")}
        if ledger.add(f"valve:{m.get('matchid')}", "credit", _day(m["time"]), detail):
            done["credited"][str(m.get("matchid"))] = mins - paid
    seen = st.get("valve_seen") or {}
    oldest, at = seen.get("oldest"), seen.get("at") or 0
    for base, s in sorted(live.items()):
        if s["void"] or not s["min"] or oldest is None or s["start"] < oldest or at < s["end"] + VOID_AFTER:
            continue
        if date.fromisoformat(str(s["day"])) < FROM or any(_over(s, *window(m)) for m in valve):
            continue
        detail = {"drill": MATCH, "active_min": s["min"], "voids": base, "started_at": s["start"],
                  "ended_at": s["end"], "why": "no Valve match"}
        if ledger.add(f"void:{base}", "void", str(s["day"]), detail):
            done["voided"].append(base)
    if n := matchvalve.stamp([played(m) for m in valve], seen, VOID_AFTER):
        done["stamped"] = n
    return done


def main() -> None:
    print(json.dumps(settle()))


if __name__ == "__main__":
    main()
