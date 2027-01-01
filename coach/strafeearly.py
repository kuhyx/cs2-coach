"""Strafe drill: a click during the stop says EARLY and the ms (idea 1798833068-4, StrafeDrill.Judge.cs Result()).

In Deathmatch 7 of his 16 moving first shots came a median of 48 ms after the counter-tap: he stops right and clicks
too soon, and "MOVING +12 u/s" did not tell him how much longer to wait. A moving shot that has "early_ms"
(StrafeDrill.Miss.cs: how much more of his slowing it needed; close with a pistol, what was left of TapS) now says
"EARLY 30 ms" in its place. Without "early_ms" he was not stopping and it stays "MOVING". The rep still fails; the
u/s stays in the row ("speed", "limit", "over") and on his console.
"""
from __future__ import annotations

CHECK = 'a shot during the stop said "EARLY <early_ms> ms", one with no early_ms "MOVING"'


def said(r: dict) -> bool:
    """A moving rep's sentence is the one its "early_ms" asks for."""
    ms, shown = r.get("early_ms"), str(r.get("hud_result"))
    if ms is None:
        return shown.startswith("MOVING")
    return shown == f"EARLY {ms:.0f} ms"


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    moving = [r for r in reps if r.get("result") == "moving"]
    return [(CHECK, any(r.get("early_ms") is not None for r in moving) and all(said(r) for r in moving))]
