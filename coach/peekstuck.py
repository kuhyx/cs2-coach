"""A bot that never shows up is no "timeout_afk" (plugins/PeekReplay/PeekReplay.Stuck.cs).

Review 1797684756: spot 9 (lap 1) and spot 5 (lap 2) timed out with the killer pulled back by the leash 647 and
653 ticks (the row's "leashed") and never seen ("saw_t" null), and were logged "timeout_afk" as if he were away;
he was playing and asked in chat what to shoot at. Now a rep that times out with no sighting either way, more than
STUCK_TICKS pulls and input from him in it (the row's "gave_input": a key or a turn of his view) is BOT_STUCK: no
try of the spot (coach.peekpool.AWAY, as timeout_afk), the same spot again, the HUD's result line "Bot stuck, rep
again". timeout_afk is only a rep with no input from him (or the scoreboard held). The self-test's rep after the
slow one holds the killer at his start, counts each tick as a pull and has the bot playing me hold W.
"""
from __future__ import annotations

BOT_STUCK = "bot_stuck"
AFK = "timeout_afk"
STUCK_TICKS = 200   # PeekReplay.Stuck.cs StuckTicks
TOLD = "Bot stuck, rep again"
RULE = f"a rep ended {BOT_STUCK} only with no saw_t, over {STUCK_TICKS} leashed ticks and input from him, never counted"
AFK_RULE = f"no {AFK} rep with no saw_t, over {STUCK_TICKS} leashed ticks and input from him: that is {BOT_STUCK}"
AGAIN = f"a {BOT_STUCK} rep that was not the last was followed by the same spot again (its lap)"
STAGED = f"the staged rep (the one after the slow rep) ended {BOT_STUCK}"


def stuck(r: dict) -> bool:
    """The row's rep (a timeout) is the bot's fault, not his: the bot never showed up while he played."""
    pulls = r.get("leashed")
    return r.get("saw_t") is None and isinstance(pulls, int) and pulls > STUCK_TICKS and r.get("gave_input") is True


def _again(reps: list[dict]) -> bool:
    return all(any(n.get("spot") == r.get("spot") and n.get("lap") == r.get("lap") for n in reps[i + 1:])
               for i, r in enumerate(reps[:-1]) if r.get("result") == BOT_STUCK)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    held = [r for r in reps if r.get("result") == BOT_STUCK]
    return [(RULE, bool(reps) and all(r.get("counted") is False and stuck(r) for r in held)),
            (AFK_RULE, bool(reps) and not any(stuck(r) for r in reps if r.get("result") == AFK)),
            (AGAIN, bool(reps) and _again(reps)),
            (STAGED, bool(held))]
