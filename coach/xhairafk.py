"""The crosshair drill pauses a rep he is away from (plugins/XhairReplay/XhairReplay.Away.cs, idea 1797606364-0).

Review 1797606364: in session de_dust2 his input log shows no mouse or button input for up to 100 s across reps
228-239 (he was only typing letter keys); the 10 timeout_unseen reps of about 7.5 s on spots he had played normally
counted as lost and weighed those spots up. A 2-s rule run over his logs pauses 11 of that session's 254 reps (all 10
timeout_unseen ones among them) and 8 of 148 and 1 of 163 in the two Mirage sessions, all timeouts or late losses.

In Hold before his first sight of the bot, 2 s with no key and a still view (from his last input or the rep's clock),
or the scoreboard held, pauses the rep: one row {"event": "away", "why": idle|scoreboard, "spot", "label", "idle_s"}
with no "result", so the score, the weights (coach.xhairreplay.past) and the tally ignore it. The HUD's spot line says
"PAUSED (no input)" in its place. His next input (the scoreboard closed) starts the same spot again, and that rep's row
logs "afk_s" (the seconds paused, from his last input). Here: the self-test's check of its one staged pause.
"""
from __future__ import annotations

EVENT = "away"
TEST_AWAY_S = 1.0       # XhairReplay.Away.cs TestAwayS: the staged rep is back this long after the pause
CHECK = "an away rep paused with an away row (no result), then the same spot again with afk_s"


def paused(rows: list[dict]) -> int:
    return sum(r.get("event") == EVENT for r in rows)


def afk_ok(rows: list[dict]) -> bool:
    """One away row (idle, no result, spot and label); the next rep's row is the same spot again, with afk_s of at
    least the staged away time; no other rep has afk_s."""
    at = [i for i, r in enumerate(rows) if r.get("event") == EVENT]
    if len(at) != 1:
        return False
    a = rows[at[0]]
    nxt = next((r for r in rows[at[0] + 1:] if "result" in r), None)
    s = nxt.get("afk_s") if nxt else None
    return ("result" not in a and a.get("why") == "idle" and isinstance(a.get("idle_s"), (int, float))
            and nxt is not None and nxt.get("spot") == a.get("spot") and nxt.get("label") == a.get("label")
            and isinstance(s, (int, float)) and s >= TEST_AWAY_S
            and sum(r.get("afk_s") is not None for r in rows) == 1)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    return [(CHECK, afk_ok(rows))]
