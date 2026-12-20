"""A late release is a moving shot, in the peek gate too, [1797685314-0].

Review 1797685314: spot 3's reps had stops of 16 and 35 ms at 67-70 u/s, under the gun's 81.6 u/s limit, so their
rows said "moving": false, stop "release", and moving_pct (the gate's) did not count them, though the plugin
(FirstStop.Moving, idea 1797597201-0) already left such a win uncounted ("won_moving") and the DM drill and the
strafe drill call a release under 80 ms moving. moving(r) is the plugin's rule on a row: over the limit, or a
release with stop_ms under RELEASE_MIN_MS. coach.peekreplay.score counts it in moving, moving_pct (the gate's cap
on head_first_pct), and coach.peekpark in its moving cap. The row's own "moving" stays "over the limit", so
"speed over limit" is still readable from the row. HUD: the won_moving flash's text for a release reads
"WON, let go 16 ms before the shot: stop first" (PeekReplay.Stop.cs MovingText), the same line, other words.
"""
from __future__ import annotations

RELEASE_MIN_MS = 80  # PeekReplay FirstStop.ReleaseMinS: a release shot sooner after the stop is on the move


def moving(r: dict) -> bool:
    """The rep's first shot was on the move as the plugin counts it: over the limit, or a release under 80 ms."""
    return r.get("moving") is True or (r.get("stop") == "release" and (r.get("stop_ms") if r.get("stop_ms") is not None else RELEASE_MIN_MS) < RELEASE_MIN_MS)
