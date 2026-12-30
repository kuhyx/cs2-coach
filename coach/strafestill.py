"""Strafe drill: STILL shows how long he waited (idea 1797862536-3, plugins/StrafeDrill/StrafeDrill.Still.cs).

Review 1797862536: 6 of 13 results were a bare "STILL", which didn't tell him he waited 359 to 1220 ms after his
tap before the shot. A still stop with a tap this rep (the row's tap_ms, tap to shot) now shows "STILL 690 ms" as
the HUD's one sentence; with no tap it stays "STILL". Builds on idea 1797772856-1 (coach.strafelate), which names
only taps up to 0.5 s, as LATE. The stop, the gate and the score are unchanged. A tap that was not his stop is no wait:
that still stop shows "RELEASED 643 ms", or "STILL" when it can't be told (idea 1798650060-3, coach.strafelate).
"""
from __future__ import annotations

from coach import strafelate

WORD = "STILL"
CHECK = "a still stop showed the wait from his real tap to the shot, \"STILL <tap_ms> ms\", else \"RELEASED <up_ms> ms\" or \"STILL\""


def shown(r: dict) -> str:
    """The sentence a still stop's row should have shown."""
    return f"{WORD} {r['tap_ms']:.0f} ms" if r.get("real_tap") else strafelate.shown_released(r) or WORD


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every still first shot (not ended moving) showed shown(); an unfinished rep shows FINISH (coach.strafefollow), a sprayed one SPRAYED (coach.strafespray)."""
    return [(CHECK, all(r.get("hud_result") == shown(r) for r in reps
                        if r.get("stop") == "still" and r.get("moving") is False and not r.get("fast") and r.get("result") not in ("unfinished", "sprayed")))]
