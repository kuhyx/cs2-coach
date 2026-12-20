"""Rule DM's flow warm-up after a broken rule (review 1797522104, idea 4: the rule was broken three
times on the same day, moving first shots 26 -> 38 -> 41 %, while kills cleared the gate easily: the
limit is stopping under pressure, not skill).

Rule DM already starts with the counter-strafe flow (drills.json "lead_in", coach.leadin), once a
plan day. again(): when his last judged DM broke the rule on moving first shots (its MOVING_CHECK
failed), the next DM start runs the flow again first, for AGAIN_MIN minutes, unless a flow that day
had MIN_TAP % real taps (its score: clean taps over the stops in sync, a late tap is none, coach.
strafeflowsync) with MIN_SYNC % of its stops in sync, or one was played since that DM (it was offered, he
played it: DM is never locked behind another session, CLAUDE.md, so no gate on the flow's score, only the
offer). Review 1797611987, idea 4: the raw clean % (61.7 %) was close to the limit while 1 stop in 40 was
a real counter-strafe. say() is the offer's line, sent when it starts: "flow today: 2.5 % real taps
(61.7 % raw): 3 more minutes of flow first"; a flow's history row keeps clean_pct and sync_pct for it.

pairing(): each DM line in data/history.jsonl gets evidence "warmup", the flow that ended at most
WARM_MIN minutes before the DM started ({"tap_pct", "min_before"}; None: none), so the review
can compare his moving first shots with and without it (compare(), coach.review). "tap_pct" is the
flow's score, its clean taps since 740098e (coach.strafeflowsync); rows paired before this name
have it as "clean_pct", which compare() still reads.
"""
from __future__ import annotations

import statistics

from coach.dmrule import MOVING_CHECK
from coach.strafeflowsync import SYNC_MIN_PCT as MIN_SYNC

MIN_TAP = 70.0     # % clean taps (the flow's score) that day: no flow again before DM
# MIN_SYNC: % of the flow's stops in sync that day (coach.strafeflowsync)
AGAIN_MIN = 3      # the flow again after a broken DM: its minutes (a cap; its 40 stops take ~1.5)
WARM_MIN = 20      # a flow ended at most this long before a DM started is its warm-up


def _flows(h: list[dict]) -> list[dict]:
    """His verified flow sessions, oldest first."""
    return [r for r in h if r.get("drill") == "flow" and (r.get("evidence") or {}).get("verified")]


def _broke_moving(h: list[dict]) -> dict | None:
    """His last judged DM session, if it broke the rule on moving first shots."""
    judged = [r for r in h if r.get("drill") == "dm" and ((r.get("evidence") or {}).get("rules") or {}).get("kept") is not None]
    if not judged or (rules := judged[-1]["evidence"]["rules"])["kept"] is not False:
        return None
    return judged[-1] if any(c.get("what") == MOVING_CHECK and c.get("ok") is False for c in rules.get("checks") or []) else None


def _real(r: dict) -> bool:
    """A flow that opens DM: real taps (its score, over the stops in sync, a late tap is none) at
    MIN_TAP, and MIN_SYNC % of its stops in sync (a row from before has no sync_pct: its verified)."""
    ev = r["evidence"]
    return (ev.get("score") or 0) >= MIN_TAP and (ev.get("sync_pct") is None or ev["sync_pct"] >= MIN_SYNC)


def facts(log: dict | None) -> dict:
    """What a flow's history row keeps for say() beside its score: the raw clean % and the sync %."""
    return {k: (log or {}).get(k) for k in ("clean_pct", "sync_pct")}


def say(h: list[dict], day: str) -> str:
    """The line when DM starts with the flow again: the day's best flow, real taps and raw clean."""
    best = max((r["evidence"] for r in _flows(h) if r.get("date") == day), key=lambda e: e.get("score") or 0, default=None)
    if best is None:
        return f"no flow counted today: {AGAIN_MIN} more minutes of flow first"
    raw = f" ({best['clean_pct']} % raw)" if isinstance(best.get("clean_pct"), (int, float)) else ""
    return f"flow today: {best.get('score') or 0} % real taps{raw}: {AGAIN_MIN} more minutes of flow first"


def tell(h: list[dict], day: str) -> None:
    """Say it once at the start, as the match's queue nudge does (coach.matchnoshow)."""
    from coach import dmblock  # late: dmblock -> dmmaps -> history -> dmwarmup is a cycle
    dmblock._send("DM: flow first", say(h, day))


def again(h: list[dict], day: str) -> bool:
    """Should this DM start run the flow first again (`h`: the history, `day`: today)?"""
    if not (dm := _broke_moving(h)):
        return False
    flows = [r for r in _flows(h) if r.get("date") == day]
    if any(_real(r) for r in flows):
        return False
    return not any((r.get("ended") or 0) > (dm.get("ended") or 0) for r in flows)


def pairing(h: list[dict], started: object) -> dict | None:
    """The flow warming up a DM that started at `started`: its tap % and minutes before (None: none)."""
    if not isinstance(started, (int, float)):
        return None
    near = [r for r in _flows(h) if isinstance(e := r.get("ended"), (int, float)) and 0 <= started - e <= WARM_MIN * 60]
    if not near:
        return None
    return {"tap_pct": near[-1]["evidence"].get("score"), "min_before": round((started - near[-1]["ended"]) / 60, 1)}


def compare(h: list[dict]) -> list[str]:
    """The review's line: his DM moving first shots after a flow warm-up and without one, over the
    DM sessions that recorded it ([]: none did)."""
    rows = [(r["evidence"]["warmup"], mv) for r in h if r.get("drill") == "dm" and "warmup" in (r.get("evidence") or {})
            and isinstance(mv := (r["evidence"].get("rules") or {}).get("moving_pct"), (int, float))]
    if not rows:
        return []

    def say(vals: list[float]) -> str:
        return f"{statistics.fmean(vals):.1f} % ({len(vals)} sessions)" if vals else "none yet"
    warm = [mv for w, mv in rows if w]
    taps = [v for w, _ in rows if w and isinstance(v := w.get("tap_pct", w.get("clean_pct")), (int, float))]
    flow = f", the flow {statistics.fmean(taps):.0f} % clean taps" if taps else ""
    return [f"moving first shots after a flow warm-up {say(warm)}{flow}; without {say([mv for w, mv in rows if not w])}"]
