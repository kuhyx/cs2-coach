"""Strafe drill: the tap-and-click opening once a day (idea 1798650748-0, StrafeDrill.Opening.cs, coach.strafetaps).

His 3 minute session of 2026-12-30 was 19 opening reps and nothing else, right after one that had played the opening
to its 25 reps. The plugin keeps the day's opening in csgo/strafedrill/opening.json; a later session with the same
"day" (session.json: the coach's date at its start) skips one that ended and goes on with one that was cut off. A session
under SHORT_MIN minutes ends it at half its time (tap_end "time"). Every row says what the session found: "tap_before",
null or {"reps", "end"} (end null: cut off). Rows from before have none."""
from __future__ import annotations

import itertools

SHORT_MIN = 5  # StrafeDrill.Opening.cs ShortMin
ONCE = ("a second start on the same day goes on with an opening that was cut off, from its last reps, and skips one that "
        "ended: straight to the other reps")
ENDS = {"clean": "ended clean, so none here", "cap": "stopped at its cap, so none here", None: "was cut off, and went on here"}


def before(r: dict) -> tuple[int, str | None] | None:
    """The day's opening as the row's session found it: (reps, end)."""
    b = r.get("tap_before")
    return (b["reps"], b.get("end")) if b else None


def brief(rec: dict) -> dict:
    """The session review's part: an opening of an earlier session that day."""
    got = next((b for r in rec.get("rows") or [] if (b := before(r))), None) if rec.get("drill") == "strafe" else None
    return {"strafe_opening_before": f"today's tap-and-click opening had {got[0]} reps in an earlier session and "
                                     f"{ENDS.get(got[1], ENDS[None])}"} if got else {}


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's two second starts: after the second opening's first rep, and after its clean end."""
    runs = [(k, len(list(g))) for k, g in itertools.groupby(
        (r for r in reps if "result" in r), lambda r: (before(r), r.get("kind") == "tap" and not r.get("tap_back")))]
    more = runs[1][1] if len(runs) > 1 else 0
    return [(ONCE, [k for k, _ in runs] == [(None, True), ((1, None), True), ((1 + more, "clean"), False)])]
