"""Utility drill: the match target shown after a throw, and how far off his bursts were.

Review 1797520807: the first throw at a spot is the test, the second should teach, yet on
spot 1 the retry landed 870 units off and on spot 5 575 off: he guessed. After a throw with
another try at the spot to come, the UtilityDrill plugin draws where his match nade burst
(a green ring), the bots' eyes (red) and his own burst (orange); a wasted throw's HUD says
"WASTED 0.8 s" and his console how far off he was ("340 u short-left"; coach.utilbig). F8 puts him on his match spot and angles;
that throw does not count ("first" false, "shown" true). Each throw's row adds:

    "try": the try at this spot visit (1 = the first), "shown": thrown after F8,
    "target": the target was drawn for it, "land_off": {"u", "long", "left", "up"} or null
    (his burst against the match one: distance, along the line from his match spot to it,
    left of that line, above it; null when nothing burst)

score() adds land_off_first (median u of the first throws) and land_off_retry (of the later
tries, shown ones not counted): the retry should land nearer.
"""
from __future__ import annotations

from coach.xhairreplay import median

LAND_OFF = ("u", "long", "left", "up")   # plugin Miss.Row


def off(r: dict) -> float | None:
    """The row's burst distance from the match burst, or None."""
    lo = r.get("land_off")
    return lo["u"] if isinstance(lo, dict) and isinstance(lo.get("u"), (int, float)) else None


def score(reps: list[dict]) -> dict:
    first = [off(r) for r in reps if r.get("first")]
    retry = [off(r) for r in reps if (r.get("try") or 1) > 1 and not r.get("shown")]
    return {"land_off_first": median([u for u in first if u is not None]),
            "land_off_retry": median([u for u in retry if u is not None])}


def targeted(throws: list[dict]) -> bool:
    """Each later try at a spot had the target drawn, no first try did unless on F8, and every
    throw that burst says how far off (land_off with u, long, left, up)."""
    return bool(throws) and all("try" in r and "target" in r for r in throws) \
        and all(r["target"] == (r["try"] > 1 or bool(r.get("shown"))) for r in throws) \
        and all(isinstance(r.get("land_off"), dict) and all(k in r["land_off"] for k in LAND_OFF)
                for r in throws if r.get("land"))


def shown_ok(throws: list[dict]) -> bool:
    """A throw was made on F8's match angles, and none such counted."""
    shown = [r for r in throws if r.get("shown")]
    return bool(shown) and not any(r.get("first") for r in shown)


def nearer(throws: list[dict]) -> bool:
    """At some spot visit the first try burst farther from the match burst than the retry
    (the self-test's first throw of every other spot is 20 degrees off, its retry exact). A
    spot's second visit in a lap ("again", coach.utilgap) is a visit of its own."""
    by: dict[tuple, dict[int, float]] = {}
    for r in throws:
        if (u := off(r)) is not None:
            by.setdefault((r.get("spot"), r.get("lap"), bool(r.get("again"))), {})[r.get("try") or 1] = u
    return any(1 in t and 2 in t and t[1] > t[2] for t in by.values())


def checks(throws: list[dict]) -> list[tuple[str, bool]]:
    return [("after a throw the next try showed the match target, and each burst said how far off", targeted(throws)),
            ("F8's match angles: that throw did not count", shown_ok(throws)),
            ("a throw 20 degrees off burst farther from the match one than its exact retry", nearer(throws))]
