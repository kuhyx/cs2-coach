"""Rule deathmatch's rule: "tap" or "hs", whichever of his two shooting habits is further off
its target in coach.report.TARGETS (a relative gap). coach.dmdrill re-exports these.

rule() reads his matches only. pick() reads his DM sessions as well (review 1797514568: DM
showed 65 % headshots and 26 % moving first shots, which confirms tap; once he passes tap
the rule should switch on its own): once counter_hard() finds HARD_AFTER DM maps in a row
that kept their moving step (coach.dmstep; before those, verified sessions that kept the
check), each habit's value is the mean of his last RECENT verified, scored DM sessions that
measured it (moving first shots from the input log, headshots from GSI's kills), his match
average where none did. The rule then follows
his current weakest habit, and back to "tap" if his moving first shots come back. Before
that stage his matches alone pick it, as before.
"""
from __future__ import annotations

import statistics

from coach.report import TARGETS

HARD_AFTER = 3                # DM sessions in a row with moving first shots kept: past the tap stage
MOVING_CHECK = "first shots on the move (%)"
MIN_FIRST_SHOTS = 50          # fewer: the moving check is shown, not judged (review 1797522606)
RECENT = 3                    # his last DM sessions that measured a habit: its DM value
HABITS = ("moving_first_shots_pct", "hs_pct")


def moving(check: dict, first_shots: int) -> dict:
    """The moving check over fewer than MIN_FIRST_SHOTS first shots: info, not judged (ok None)."""
    return check | {"ok": None, "info": True} if first_shots < MIN_FIRST_SHOTS else check


def _mean(rows: list[dict], key: str) -> float | None:
    vals = [m[key] for m in rows if isinstance(m.get(key), (int, float))]
    return round(statistics.fmean(vals), 1) if vals else None


def _gaps(moving: float | None, hs: float | None) -> tuple[str, dict]:
    t_mv, t_hs = TARGETS["moving_first_shots_pct"][0], TARGETS["hs_pct"][0]
    gap_tap = round((moving - t_mv) / t_mv, 2) if moving is not None else None
    gap_hs = round((t_hs - hs) / t_hs, 2) if hs is not None else None
    pick = "hs" if gap_hs is not None and (gap_tap is None or gap_hs > gap_tap) else "tap"
    return pick, {"moving_first_shots_pct": moving, "hs_pct": hs, "gap_tap": gap_tap, "gap_hs": gap_hs}


def rule(matches: list[dict]) -> tuple[str, dict]:
    """("tap" | "hs", why): the habit further off its target, from his matches."""
    return _gaps(_mean(matches, "moving_first_shots_pct"), _mean(matches, "hs_pct"))


def _dm(past: list[dict]) -> list[dict]:
    """His verified DM sessions with a score (no offline game, long enough), oldest first."""
    return [x["evidence"] for x in past if x.get("drill") == "dm" and (x.get("evidence") or {}).get("verified")
            and x["evidence"].get("score") is not None]


def counter_hard(past: list[dict]) -> bool:
    """The tap rule's second stage: HARD_AFTER kept in a row, once is enough. Each DM map whose
    step was judged counts on its own, kept or not (coach.dmstep's step_kept, review 1797531901),
    instead of whole sessions; a session with no such map (before them) counts as one if verified:
    its moving first shots within MOVING_MAX."""
    run = 0
    for x in past:
        ev = (x.get("evidence") or {}) if x.get("drill") == "dm" else {}
        rules = ev.get("rules") or {}
        oks = [m["step_kept"] for m in rules.get("maps") or [] if m.get("step_kept") is not None] or [
            c["ok"] for c in rules.get("checks") or [] if ev.get("verified") and c.get("what") == MOVING_CHECK
            and c.get("ok") is not None]
        for ok in oks:
            run = run + 1 if ok else 0
            if run >= HARD_AFTER:
                return True
    return False


def session(ev: dict) -> dict:
    """One DM session's habits: moving first shots (judge's "moving_pct", any rule; the tap
    rule's check before it kept that) and headshot kills (GSI) in %."""
    rules = ev.get("rules") or {}
    moving = rules.get("moving_pct")
    if moving is None:
        moving = next((c.get("value") for c in rules.get("checks") or [] if c.get("what") == MOVING_CHECK), None)
    kills = ev.get("kills")
    hs = round(100 * (ev.get("hs") or 0) / kills, 1) if isinstance(kills, int) and kills > 0 else None
    return {"moving_first_shots_pct": moving, "hs_pct": hs}


def dm_values(past: list[dict]) -> dict:
    """Each habit's mean over his last RECENT DM sessions that measured it, and how many did."""
    rows = [session(ev) for ev in _dm(past)]
    out: dict = {}
    for key in HABITS:
        has = [r for r in rows if r[key] is not None][-RECENT:]
        out[key], out[key.replace("_pct", "_sessions")] = _mean(has, key), len(has)
    return out


def pick(matches: list[dict], past: list[dict]) -> tuple[str, dict]:
    """rule() from his matches, or, once he passed the tap stage (counter_hard), from his recent
    DM sessions first and his matches where DM measured nothing; why["dm"] has the DM values."""
    if not counter_hard(past):
        return rule(matches)
    dm = dm_values(past)
    vals = [dm[k] if dm[k] is not None else _mean(matches, k) for k in HABITS]
    r, why = _gaps(*vals)
    return r, why | {"dm": dm, "matches": {k: _mean(matches, k) for k in HABITS}}
