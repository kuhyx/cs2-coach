"""Trade drill: the first rep waits for him (plugins/TradeDrill/TradeDrill.Ready.cs).

Review 1797609176: rep 1 started 5 s after he joined, the MATCH START banner still on screen and no key
held; the cue came 1.19 s in and the rep counted as missed_unseen. Until a rep has run since he joined, the
rep waits ("Ready: move to start") for his first input after the spawn, then READY_S more; only then does its
clock start and its cue come (cue_s as ever). That rep's row logs "ready_s", its spawn to its clock's start;
every other row has none. In the self-test the bot playing him gives input TEST_INPUT_S after its spawn.
"""
from __future__ import annotations

READY_S = 1.5          # after his first input: this long, then the rep's clock
TEST_INPUT_S = 0.5     # the self-test's bot: its input this long after its spawn
SLACK_S = 0.5          # ticks, the server's frame time
CHECK = "the first rep waited for his input, then 1.5 s, before its clock and cue (ready_s); no other rep waited"


def ready_ok(reps: list[dict]) -> bool:
    """The first rep's ready_s is the self-test's input plus READY_S; no other rep has one."""
    if not reps or not isinstance(w := reps[0].get("ready_s"), (int, float)):
        return False
    lo = TEST_INPUT_S + READY_S
    return lo <= w <= lo + SLACK_S and all(r.get("ready_s") is None for r in reps[1:])
