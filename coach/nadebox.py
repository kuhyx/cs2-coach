"""A miss's fix from his own landed aim (NadeDrill LandBox.cs, review 1797759620: Jungle missed 3
times, 289 u off, and each time the HUD said "aim 4° HIGHER, 1° more LEFT", the book angle's fix.
His height (3.7 to 3.9° below the book angle) sat inside his landed range (2.5 to 7.3° below);
only his side (1.0 to 1.1° right) was outside his landed one (up to 0.9° right)).

Once the lineup has MIN or more landed throws in the session, a miss's why names its aim by the box
of those landed aims (their dpitch and dyaw ranges) in place of the book angle's: an axis inside it
says "height OK" or "side OK", one outside says its distance to the box's edge, fix():
"height OK · 0.2° more LEFT". Fewer landed: the book angle's "aim 4° HIGHER, 1° more LEFT".
checks() is the self-test's: every miss's why carries what expected() says, or no OK word.

Review 1797769308 (Cart's bounce, lap 4: "0.2° LOWER · side OK" at a dyaw of -7.9°, because the box
held an EDGE landing at -8.5° yaw, 161 u off; his centred Cart throws sat at -0.6 to +0.1° yaw): the
box is built only from the landings graded "centred" (coach.nadeedge), CENTRED_MIN or more of them;
fewer: the book angle's fix. Cart's bounce then says "7.3° more LEFT" (past the box's -0.6° edge; the
review's "7.9° more RIGHT" had the side flipped, see LandBox.Book). The row's "box_from" says which:
"centred" or "book" (None: no aim), box_from().
"""
from __future__ import annotations

MIN = 5       # the plugin's LandBox.Min: landed throws of the lineup before his range stands in for the book angle
HAIR = 0.05   # LandBox.Hair: degrees past the box's edge that count
CENTRED_MIN = 3   # LandBox.CentredMin: centred landings (not edge ones) the box is built from
AXES = ("dpitch", "dyaw")


def _aim(r: dict) -> tuple[float, float] | None:
    return (r["dpitch"], r["dyaw"]) if all(isinstance(r.get(k), (int, float)) for k in AXES) else None


def _axis(landed: list[tuple[float, float]], aim: tuple[float, float], k: int) -> str:
    lo, hi, v = min(a[k] for a in landed), max(a[k] for a in landed), aim[k]
    o = v - hi if v > hi else v - lo if v < lo else 0
    if abs(o) < HAIR:
        return ("height", "side")[k] + " OK"
    word = ("HIGHER" if o > 0 else "LOWER") if k == 0 else ("more RIGHT" if o > 0 else "more LEFT")
    return f"{abs(o):.1f}° {word}"


def fix(landed: list[tuple[float, float]], aim: tuple[float, float], least: int = MIN) -> str | None:
    """LandBox.Fix: `aim` against the box of `landed`; None with fewer than `least` landed."""
    if len(landed) < least:
        return None
    return _axis(landed, aim, 0) + " · " + _axis(landed, aim, 1)


def expected(rows: list[dict]) -> list[str | None]:
    """Per row (in order): the box fix its lineup's centred landings before it give it (None: none)."""
    lands: dict[tuple, list] = {}
    out: list[str | None] = []
    for r in rows:
        key, aim = (r.get("session"), r.get("label")), _aim(r)
        out.append(fix(lands.get(key, []), aim, CENTRED_MIN) if aim else None)
        if r.get("result") == "landed" and r.get("grade") == "centred" and aim:
            lands.setdefault(key, []).append(aim)
    return out


def box_from(rows: list[dict]) -> list[str | None]:
    """Per row: the "box_from" the plugin logs, "centred" (its box fix) or "book" (None: no aim)."""
    return [None if not _aim(r) else "book" if w is None else "centred" for r, w in zip(rows, expected(rows))]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    miss = [(r, w) for r, w in zip(rows, expected(rows)) if r.get("landed") is False and r.get("how") != "stuck"
            and isinstance(r.get("why"), str)]
    return [(f"a miss after {CENTRED_MIN} centred landings of its lineup named its aim by their range (height OK, side OK or the distance past it), "
             "an earlier one by the book angle", all(w in r["why"] if w and r.get("aim_in_range") is not True else " OK" not in r["why"] for r, w in miss)),
            ('every thrown row logged where its fix came from ("box_from": centred or book)',
             all(r.get("box_from") == b for r, b in zip(rows, box_from(rows)) if r.get("how") != "stuck"))]
