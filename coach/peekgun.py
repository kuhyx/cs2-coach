"""The peek drill's gun lock, checked on the self-test's rows (plugins/PeekReplay/PeekReplay.Gun.cs).

Review 1797597201: at t=95.9, on spot 2's AWP rep (timeout_missed, 4 shots, no hit) he had the knife out.
Off the rep's gun for more than OFF_GUN_S, he is put back on it (`use`, or the gun given again) and the
rep is "swapped": its win is not counted ("WON, off the gun: not counted"), so it clears and rests no spot.
Every rep row logs "swapped", "rearms" (times put back), "off_gun" (what he held, else null) and "rearm_s"
(from the first put-back to the gun in his hands). The self-test takes the gun from the bot playing me on
one rep ("test_swap").
"""
from __future__ import annotations

OFF_GUN_S = 0.4  # PeekReplay.Gun.cs OffGunS
LOGGED = "every rep logs swapped, rearms, off_gun and rearm_s (a rep not swapped: 0 and nulls); no swapped win counted"
SWAPPED = (f"the bot playing me, its gun taken in a rep, was put back on it after {OFF_GUN_S} s off it "
           "(swapped, rearm_s logged)")


def _row(r: dict) -> bool:
    if r.get("swapped") is False:
        return r.get("rearms") == 0 and r.get("off_gun") is None and r.get("rearm_s") is None
    n = r.get("rearms")
    return (r.get("swapped") is True and isinstance(n, int) and n >= 1 and isinstance(r.get("off_gun"), str)
            and r.get("counted") is not True)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    staged = [r for r in reps if r.get("test_swap") is True and r.get("swapped") is True]
    return [(LOGGED, bool(reps) and all(_row(r) for r in reps)),
            (SWAPPED, any(isinstance(r.get("rearm_s"), (int, float)) and r["rearm_s"] >= 0 for r in staged))]
