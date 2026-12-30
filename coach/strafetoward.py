"""Strafe drill: the bot off his crosshair on the side he strafes toward (review 1798639088, StrafeDrill.Toward.cs).

In 4 of 5 stills with a key held he used his feet to bring the enemy to the crosshair. The plugin's rows carry
"seen_off_deg", "shot_off_deg", "toward" (his held A/D key pointed to the bot's side as it came into sight; null:
never in sight) and "off_rep" ("placed", "no_place"). line() compares the moving first shots of toward reps with
the rest, silent under MIN shots on either side. Older rows have none of these fields and are left out.
"""
from __future__ import annotations

from coach import strafetaps, strafewide

MIN = 5


def score(rs: list[dict]) -> dict:
    """"toward_shots"/"toward_moving_pct" and "other_shots"/"other_moving_pct": A/D reps with a first shot."""
    out: dict = {}
    shot = [r for r in strafetaps.out(rs) if r.get("kind") != "w" and r.get("moving") is not None and not r.get("wide")]
    for name, side in (("toward", True), ("other", False)):
        mine = [bool(r["moving"]) for r in shot if r.get("toward") is side]
        out[f"{name}_shots"] = len(mine)
        out[f"{name}_moving_pct"] = round(100 * sum(mine) / len(mine), 1) if mine else None
    return out


def line(rs: list[dict]) -> str:
    """The review's sentence; "" with too few reps."""
    s = score(rs)
    if min(s["toward_shots"], s["other_shots"]) < MIN:
        return ""
    return (f"enemy on the side you strafe toward: {s['toward_moving_pct']:.0f} % of first shots moving "
            f"({s['toward_shots']}), else {s['other_moving_pct']:.0f} % ({s['other_shots']})")


def facts(h: list[dict]) -> list[str]:
    """One line per strafe session of `h` (the last 5) with enough reps, then the bands over the sessions."""
    return [f"{x.get('date') or ''}: {ln}" for x in h[-5:]
            if x.get("drill") == "strafe" for ln in (line(x.get("rows") or []), strafewide.line(x.get("rows") or [])) if ln] \
        + [ln for ln in [strafewide.bands(h)] if ln]


def brief(rec: dict) -> dict:
    """The session review's part for a strafe session."""
    rs = rec.get("rows") or [] if rec.get("drill") == "strafe" else []
    return {k: ln for k, ln in (("strafe_toward", line(rs)), ("strafe_wide", strafewide.line(rs))) if ln}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: a bot placed off the crosshair was seen toward his strafe, 8 to 20 degrees off, and shot
    at; such a rep has no other variant."""
    placed = [r for r in reps if r.get("off_rep") == "placed" and not r.get("wide")]
    ok = any(r.get("toward") and 6 <= (r.get("seen_off_deg") or 0) <= 24 and r.get("shot_off_deg") is not None
             for r in placed)
    return [("a bot came off the crosshair toward his strafe (toward, seen_off_deg, shot_off_deg), on a plain rep",
             ok and not any(r.get("kind") in ("tap", "w") or r.get("seed") or r.get("peek") or r.get("test_late")
                            or r.get("test_unseen") for r in placed)),
            *strafewide.checks(reps)]
