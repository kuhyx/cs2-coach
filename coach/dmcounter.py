"""Rule deathmatch under "tap": counter-strafes are part of the rule (review 1797520982:
released stops, 25 % of his first shots, slide into the shot yet passed the moving check, and
only 4.3 % were counter-strafes; one who never counter-strafes still passed by sliding).

check(): "counter-strafed stops (% of stops from movement)", coach.inputs'
counter_of_moving_stops_pct (counter / (counter + release + moving)), at least COUNTER_MIN.
A hard check from the first session on; before, it was "info" until coach.dmrule.counter_hard
found 3 DM sessions in a row with moving first shots kept (stage 2 still lets pick() move the
rule on). gate(): while it is broken the session's score is held under the gate (KILLS_CAP),
the way session_math.counter_gate holds the strafe drill's counter % under its gate while he
moved or released too often: kills alone don't pass DM without counter-strafes.
line(): the review line's moving first shots on W/S and on A/D (review 1797522606: running in on W
or shooting mid-strafe, the fixes differ), median stop to shot (all, counter, release), the held score.
"""
from __future__ import annotations

COUNTER_MIN = 30.0            # % counter-strafed of his stops from movement (counter, release, moving)
COUNTER_CHECK = "counter-strafed stops (% of stops from movement)"
KILLS_CAP = 24.9              # kills_10min while counter-strafes are under COUNTER_MIN: under the gate (25)


def check(counter_pct: float | None) -> dict:
    """The tap rule's counter-strafe check (dmdrill's check format), unjudged if unmeasured."""
    ok = None if counter_pct is None else counter_pct >= COUNTER_MIN
    return {"what": COUNTER_CHECK, "value": counter_pct, "limit": COUNTER_MIN, "higher": True, "ok": ok}


def gate(score: float | None, checks: list[dict]) -> float | None:
    """The score, held at KILLS_CAP while the counter-strafe check is broken."""
    broke = any(c["what"] == COUNTER_CHECK and c["ok"] is False for c in checks)
    return min(score, KILLS_CAP) if broke and score is not None else score


def line(rules: dict) -> str:
    """"; moving first shots W/S N %, A/D N %", "; median stop to shot N ms" and
    "; score S held at 24.9 (...)", each if it applies."""
    out = ""
    if (ws := rules.get("moving_ws_pct")) is not None and (ad := rules.get("moving_ad_pct")) is not None:
        out += f"; moving first shots W/S {ws} %, A/D {ad} %"
    if (ms := rules.get("stop_to_shot_ms")) is not None:
        out += f"; median stop to shot {ms:.0f} ms"
        if apart := [f"{k} {v:.0f}" for k in ("counter", "release") if (v := rules.get(f"{k}_stop_ms")) is not None]:
            out += f" ({', '.join(apart)})"  # the release ones slide (review 1797522104)
    if (held := rules.get("held_from")) is not None:
        out += f"; score {held} held at {KILLS_CAP} (counter-strafed stops under {COUNTER_MIN})"
    return out
