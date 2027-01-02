"""Trade drill: a rep he was away from ends "afk" (plugins/TradeDrill/TradeDrill.Afk.cs).

Review 1797757861: the cue frames at t 70.36, 82.11, 110.84 and 127.55 show the Esc menu and the scoreboard over
live reps, logged lost and missed_unseen; they slowed spot 1 (the since removed ladder) and parked it. The plugin now ends a rep
with no key and a still view in Wait after 8 s (since his last input or the rep's clock: the leash asks him to
stand still there, review 1797770943) or in Live after 2 s (since his last input or the cue), or with the
scoreboard held, as result "afk" ("why": idle|scoreboard, "phase": wait|live, "idle_s"): no try, no park
count, no hint. The rep waits (PAUSED) for his next input, the session's clock gets that time back, the same spot
and try come again with the cue 1.5 s after it, and that rep's row logs "afk_s". Here: afk reps out of the score
(coach.tradevoid.counted) and the self-test's check of its staged pause.
"""
from __future__ import annotations

from coach import tradeleash, tradestill

AFK = "afk"
TEST_REP = 4            # the self-test's bot is away in the rep after its 4th counted one (TradeDrill.Afk.cs TestAfkTries)
AWAY_S = 2.0            # TradeDrill.Afk.cs AfkS: idle this long in Live (since the cue) pauses
WAIT_AWAY_S = 8.0       # TradeDrill.Afk.cs WaitAfkS: ... in Wait; afk_s has it and the time paused
CHECK = "an away rep ended afk after 8 s in the wait with no input, then the same spot and try came again with afk_s and its cue"


def away(reps: list[dict]) -> int:
    return sum(r.get("result") == AFK for r in reps)


def afk_ok(rows: list[dict]) -> bool:
    """The self-test's one afk rep: idle in Wait, no trade; the next rep the same spot and try, its afk_s over AWAY_S,
    its cue 1-2.5 s in; no other row has afk_s."""
    rs = [r for r in rows if "result" in r]
    at = [i for i, r in enumerate(rs) if r["result"] == AFK]
    if len(at) != 1 or at[0] + 1 >= len(rs) or sum(r["result"] not in ("void", AFK) for r in rs[:at[0]]) != TEST_REP:
        return False
    a, nxt = rs[at[0]], rs[at[0] + 1]
    s = nxt.get("afk_s")
    return (a.get("why") == "idle" and a.get("phase") == "wait" and a.get("traded") is False
            and (a.get("idle_s") or 0) >= WAIT_AWAY_S and (nxt.get("spot"), nxt.get("run")) == (a.get("spot"), a.get("run"))
            and isinstance(s, (int, float)) and s > WAIT_AWAY_S and 0.9 <= tradeleash.drawn_cue_s(nxt) <= 2.6
            and sum(r.get("afk_s") is not None for r in rs) == 1)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, afk_ok(rows)), *tradestill.checks(rows)]
