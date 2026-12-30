"""Strafe drill: the bot far off his crosshair, on either side (idea 1798462069-5, StrafeDrill.Wide.cs).

One in three of the bot-off-crosshair reps has "wide": true and "wide_side" ("toward" his strafe or "away").
coach.strafetoward leaves them out of its two shares; line() counts their moving first shots apart, as counts, since a
session has only about four. Rows from before have no "wide" and stay out."""
from __future__ import annotations

from coach import strafetaps

FIELDS = ("wide", "wide_side", "bot_react_s")
MIN = 3
CHECK = "a bot came far off the crosshair (wide, 20 to 45 degrees, its side on the row) and was shot at"


def line(rs: list[dict]) -> str:
    """The review's sentence; "" under MIN wide reps with a first shot."""
    shot = [r for r in strafetaps.out(rs) if r.get("wide") and r.get("moving") is not None]
    if len(shot) < MIN:
        return ""
    sides = [(s, [r["moving"] for r in shot if r.get("wide_side") == s]) for s in ("toward", "away")]
    return (f"enemy 20 to 45 degrees off the crosshair: {sum(r['moving'] for r in shot)} of {len(shot)} first shots moving ("
            + ", ".join(f"{sum(m)} of {len(m)} {s} your strafe" if s == "toward" else f"{sum(m)} of {len(m)} away from it"
                        for s, m in sides) + ")")


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's (seen_off_deg: the bot playing me strafes on between the placing and the first look)."""
    return [(CHECK, any(r.get("wide") and r.get("wide_side") in ("toward", "away") and r.get("shot_off_deg") is not None
                        and 14 <= (r.get("seen_off_deg") or 0) <= 52 for r in reps))]
