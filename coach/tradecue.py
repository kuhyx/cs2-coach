"""Trade drill: where he looked and how fast he moved at the cue (plugins/TradeDrill/TradeDrill.Cue.cs).

Review 1797609176: two kinds of loss, on the killer but walking (t 139.4, A+W held, shot at 0.76 s) and facing
about 90 degrees away (t 288.67, A site crates), and the rep rows could not tell them apart; 5 of the 7 cue stills
had a movement key held. Each rep row logs "cue_speed" (u/s) and "cue_off_deg" (degrees between his view and the
line from his eye to the killer's head, coach.xhairreplay.off_deg's measure) at the cue, and "shot_off_deg", the
same angle at his first shot (none without one). The TRADE! flash names one: "looking 85 deg away" over
CUE_OFF_MAX, else "moving at the cue: 140 u/s" over his gun's limit (the row's "limit", coach.tradestop).

score() splits the losses (a rep with no kill: lost or missed_*) by cause, so the review can name it: off_angle
(cue_off_deg over CUE_OFF_MAX), else moving (over the limit at the cue, or his first shot on the move,
coach.tradestop.on_the_move), else aim (looking and standing right, no kill). Rows from before have no cause.
"""
from __future__ import annotations

from coach import tradestop

CUE_OFF_MAX = 30.0              # degrees off the killer's head at the cue: off_angle
CAUSES = ("off_angle", "moving", "aim")
NO_KILL = ("lost", "missed_unseen", "missed_noshot", "missed_late", "no_swing", "blind_fire")
LOGGED = ("every rep logged his speed and view off the killer's head at the cue, "
          "and the view off at his first shot exactly when he shot")


def num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def cause(r: dict) -> str | None:
    """Why a rep with no kill was lost (one of CAUSES); None for a kill or a row without the cue fields."""
    if r.get("result") not in NO_KILL or not num(r.get("cue_off_deg")):
        return None
    if r["cue_off_deg"] > CUE_OFF_MAX:
        return "off_angle"
    moving = num(r.get("cue_speed")) and r["cue_speed"] > (r.get("limit") or 0) or tradestop.on_the_move(r)
    return "moving" if moving else "aim"


def cue_score(reps: list[dict]) -> dict:
    """"losses": each cause's count of the reps with no kill and the cue fields."""
    cs = [cause(r) for r in reps]
    return {"losses": {c: cs.count(c) for c in CAUSES}}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's cue check over its rep rows (yaw and pitch combined: up to about 255 degrees)."""
    return [(LOGGED, bool(reps) and all(
        num(r.get("cue_speed")) and r["cue_speed"] >= 0 and num(r.get("cue_off_deg")) and 0 <= r["cue_off_deg"] <= 270
        and num(r.get("shot_off_deg")) is (r.get("first_shot_s") is not None) for r in reps))]
