"""Trade drill: holding still before the TRADE! cue is not idle (plugins/TradeDrill/TradeDrill.Afk.cs).

Review 1797770943: 6 of 39 rows were "afk" at idle_s exactly 2.0 while he held his spot (the leash asks him to
stand still in the wait, cues up to 2.58 s); three paused in Live 0.09, 0.14 and 0.28 s after the cue, and the frame
at t 63.01 shows him still with no keys; those pauses replayed the rep (afk_s up to 6.1 s). Now in the wait only the
scoreboard pauses at once, idle after 8 s (WaitAfkS); in Live the idle clock starts at the cue (AfkS after it).
Self-test: the rep after the 5th counted one (TestStillTries) the bot holds still 3 s from the rep's clock, its cue
2.55 s in: that rep goes Live and ends with a result, its row "test_still" true, and no rep pauses afk in Live.
"""
from __future__ import annotations

STILL_CUE_S = 2.55      # TradeDrill.Afk.cs TestStillCueS: past AfkS from the rep's clock
CHECK = "the bot held still past a 2.55 s cue: the rep went Live and ended with a result, not afk"


def still_ok(rows: list[dict]) -> bool:
    rs = [r for r in rows if "result" in r]
    still = [r for r in rs if r.get("test_still") is True]
    if len(still) != 1:
        return False
    s = still[0]
    return (s.get("result") not in ("afk", "void") and isinstance(s.get("secs"), (int, float))
            and abs((s.get("cue_s") or 0) - STILL_CUE_S) < 0.05
            and not any(r.get("result") == "afk" and r.get("phase") == "live" for r in rs))


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, still_ok(rows))]
