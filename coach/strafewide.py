"""Strafe drill: the bot far off his crosshair, on either side (idea 1798462069-5, StrafeDrill.Wide.cs).

One in three of the bot-off-crosshair reps has "wide": true and "wide_side" ("toward" his strafe or "away").
coach.strafetoward leaves them out of its two shares; line() counts their moving first shots apart, as counts, since a
session has only about four. Rows from before have no "wide" and stay out.

"off_band": the degrees a placed rep was drawn from; half of the wide ones are 20 to 30 (idea 1798460611-4: in 4 stills
where he clicked while still turning, the enemy was 20 to 26 degrees off). bands() compares the moving share by band.
A session has about two reps in a wide band, so it adds up the last POOL sessions with such reps, and it is silent
until every band has BAND_MIN first shots (none moving in 8 still allows a share of 30 %)."""
from __future__ import annotations

from coach import strafetaps

FIELDS = ("wide", "wide_side", "off_band", "bot_react_s")
MIN = 3
BANDS = {"8-20": (8, 20), "20-30": (20, 30), "30-45": (30, 45)}
BAND_MIN, POOL = 8, 8
DRIFT = 7  # degrees: the bot playing me strafes on between the placing and the first look
CHECK = "a bot came far off the crosshair (wide, 20 to 45 degrees, its side and band on the row) and was shot at"


def line(rs: list[dict]) -> str:
    """The review's sentence; "" under MIN wide reps with a first shot."""
    shot = [r for r in strafetaps.out(rs) if r.get("wide") and r.get("moving") is not None]
    if len(shot) < MIN:
        return ""
    sides = [(s, [r["moving"] for r in shot if r.get("wide_side") == s]) for s in ("toward", "away")]
    return (f"enemy 20 to 45 degrees off the crosshair: {sum(r['moving'] for r in shot)} of {len(shot)} first shots moving ("
            + ", ".join(f"{sum(m)} of {len(m)} {s} your strafe" if s == "toward" else f"{sum(m)} of {len(m)} away from it"
                        for s, m in sides) + ")")


def band(r: dict) -> str | None:
    """A placed rep's band; one from before the field that is not wide was drawn from 8 to 20 degrees."""
    return r.get("off_band") or ("8-20" if r.get("off_rep") == "placed" and not r.get("wide") else None)


def bands(h: list[dict]) -> str:
    """The moving first shots by band over the strafe sessions of `h` (oldest first); "" while a band has under BAND_MIN."""
    per = [[r for r in x.get("rows") or [] if band(r) in BANDS and r.get("moving") is not None]
           for x in h if x.get("drill") == "strafe"]
    per = [rs for rs in per if rs][-POOL:]
    by = {b: [r["moving"] for rs in per for r in rs if band(r) == b] for b in BANDS}
    if min(len(m) for m in by.values()) < BAND_MIN:
        return ""
    return (f"moving first shots by how far off the crosshair the enemy came, over {len(per)} session(s): "
            + ", ".join(f"{lo} to {hi} degrees {sum(by[b])} of {len(by[b])} ({100 * sum(by[b]) / len(by[b]):.0f} %)"
                        for b, (lo, hi) in BANDS.items()))


def brief(rec: dict, h: list[dict]) -> dict:
    """The session review's part: the bands up to this session, never one played after it (coach.reviewhistory)."""
    if rec.get("drill") != "strafe":
        return {}
    t = rec.get("started") or 0
    ln = bands([x for x in h if (x.get("started") or 0) < t] + [rec])
    return {"strafe_bands": ln} if ln else {}


def _banded(r: dict) -> bool:
    """A placed rep's row has the band it was drawn from: 8 to 20 degrees, a wide one 20 to 30 or 30 to 45."""
    return r.get("off_band") in BANDS and (r["off_band"] == "8-20") != bool(r.get("wide"))


def _seen(r: dict) -> bool:
    lo, hi = BANDS[r["off_band"]]
    return lo - DRIFT <= (r.get("seen_off_deg") or 0) <= hi + DRIFT


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every placed rep has its band, one wide rep was seen in it and shot at."""
    placed = [r for r in reps if r.get("off_rep") == "placed"]
    return [(CHECK, all(_banded(r) for r in placed)
             and any(r.get("wide") and r.get("wide_side") in ("toward", "away") and r.get("shot_off_deg") is not None
                     and _seen(r) for r in placed))]
