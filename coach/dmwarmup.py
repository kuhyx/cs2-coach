"""Rule DM's flow warm-up, as the review sees it (review 1797522104, idea 4: the rule was broken three
times on the same day, moving first shots 26 -> 38 -> 41 %).

Rule DM no longer starts with the counter-strafe flow (kuhy, 2026-12-21: "drop this warmup": no
lead_in in drills.json, so no flow first and no flow again after a broken DM); a flow he plays on his
own still counts. A flow's history row keeps clean_pct and sync_pct beside its score (facts()).

pairing(): each DM line in data/history.jsonl gets evidence "warmup", the flow that ended at most
WARM_MIN minutes before the DM started ({"tap_pct", "min_before"}; None: none), so the review
can compare his moving first shots with and without it (compare(), coach.review). "tap_pct" is the
flow's score, its clean taps since 740098e (coach.strafeflowsync); rows paired before this name
have it as "clean_pct", which compare() still reads.
"""
from __future__ import annotations

import statistics

WARM_MIN = 20      # a flow ended at most this long before a DM started is its warm-up


def _flows(h: list[dict]) -> list[dict]:
    """His verified flow sessions, oldest first."""
    return [r for r in h if r.get("drill") == "flow" and (r.get("evidence") or {}).get("verified")]


def facts(log: dict | None) -> dict:
    """What a flow's history row keeps beside its score: the raw clean % and the sync %."""
    return {k: (log or {}).get(k) for k in ("clean_pct", "sync_pct")}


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
