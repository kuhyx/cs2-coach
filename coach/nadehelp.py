"""The lineups drill's help by the size of the miss (NadeDrill Help.cs, review 1797596074: a 3.7°
miss on spot 1 and a 44.3° miss on spot 2 both got the full marks next).

After a counted miss that leaves the spot on, err = hypot(dpitch, dyaw) picks the next try's help,
the row's "help_level": "fade" (err under NEAR_DEG, the burst within NEAR_RINGS rings: the next try
only the aim mark for 1 s, the view "nudge", no picture), "learn" (err over FAR_DEG: the picture,
then a try on the exact angles, the view "learn", and a retest) or "hints" (the rest, a stuck one).
Every other row's help_level is None.

The self-test stages NEAR, the first spot again with its target 2 rings off: its exact throws
(the first's land in its ring) miss by 1 to 3 rings, err 0, so its first throw's help is "fade".
"""
from __future__ import annotations

import math

NEAR_DEG, FAR_DEG, NEAR_RINGS = 6.0, 20.0, 3.0   # the plugin's Help.NearDeg, FarDeg, NearRings
NEAR = " (near miss)"   # the staged copy's label ends so


def level(dpitch: float | None, dyaw: float | None, dist: float | None, radius: float) -> str:
    """Help.Level: the help after a counted miss with its error (None: no throw) and burst distance."""
    if dpitch is None or dyaw is None:
        return "hints"
    err = math.hypot(dpitch, dyaw)
    if err > FAR_DEG:
        return "learn"
    return "fade" if err < NEAR_DEG and dist is not None and dist <= NEAR_RINGS * radius else "hints"


def stage(first: dict) -> dict:
    """The first spot again, its target 2 rings off."""
    off = 2 * first.get("radius", 90.0)
    return {**first, "label": first["label"] + NEAR, "land": [first["land"][0] + off, *first["land"][1:]]}


def counted_miss(r: dict) -> bool:
    """A miss the help follows: a first throw, not shown, not target_suspect (Help.cs)."""
    return bool(r.get("first")) and not r.get("shown") and not r.get("suspect") and not r.get("landed")


def fits(r: dict) -> bool:
    """Its help_level is level()'s (the row has no ring: a "fade" needs only a burst)."""
    h = r.get("help_level")
    dp, dy = r.get("dpitch"), r.get("dyaw")
    return h == level(dp, dy, None, 1.0) or h == "fade" == level(dp, dy, r.get("dist"), math.inf)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows (with "landed"), in order."""
    pairs = [(a, b) for a, b in zip(rows, rows[1:]) if a.get("help_level") is not None]
    near = [(a, b) for a, b in pairs if str(a.get("label")).endswith(NEAR)]
    view = {"fade": "nudge", "learn": "learn", "hints": "hints"}
    return [("a counted miss logged its help by its error, the next try had it: hints the marks, a near miss the aim only",
             bool(pairs) and all(counted_miss(a) and b.get("spot") == a.get("spot") and b.get("view") == view[a["help_level"]]
                                 and fits(a) for a, b in pairs)
             and all(r.get("help_level") is None for r in rows if not counted_miss(r))),
            (f"a near miss ({NEAR_DEG:.0f}°, {NEAR_RINGS:.0f} rings) got the aim for 1 s next, no picture",
             bool(near) and all(a["help_level"] == "fade" and b.get("view") == "nudge" and b.get("level") == "fade"
                                and b.get("pictured") is None for a, b in near))]
