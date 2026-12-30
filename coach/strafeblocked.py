"""Strafe drill: a rep where the bot was never in his line of sight is "blocked", no fail (StrafeDrill.Blocked.cs).

Review 1797861631: Under A (spot 6, 277 u) took 19 of 99 reps; it gave all 4 PARKED reps, 5 of the 6 unseen
timeouts and 3 losses with NO SHOT. Builds on idea 1797772856-3 (coach.strafeunseen) and idea 1797521996-0 (the
spray drill's line of sight). From the bot's appearing, every 0.1 s until he is seen (coach.strafehit), then every
0.25 s, and once more when the rep ends unseen, the plugin traces his eye to the bot's chest. A timeout he never
saw the bot in with every trace blocked is "blocked": no lap rep, no weight, "BLOCKED" on the HUD in place of
"NO SHOT". Each rep row has "sight_n" (its traces) and "sight_clear" (the clear ones). A blocked rep counts in the
spot's unseen run (coach.strafeunseen.UNSEEN_N in a row drop it: kept in a row, as a seen rep shows he does see the
bot there); the drop's row ("spot_unseen") and console line give his place ("me") and the bot's ("killer"). A PARKED
rep at such a spot (its unseen run on, or its contact point blocked from his eye) adds no weight, and leaves the run
as it was (he never saw the bot in it).
score() leaves blocked reps out of the reps and wins (strafeseed.score) and counts them as "blocked".
The self-test's staged unseen reps keep the bot far under the map, so their traces are blocked. Its check also wants
a clear trace on a rep where his bullet hit the bot, won or not: 2 of 15 runs (2026-12-22) had no won rep, and failed.
"""
from __future__ import annotations

BLOCKED = "blocked"
STAGED = "the staged unseen reps were blocked (every trace to him blocked, BLOCKED on the HUD), a fought rep's trace was clear"


def _n(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def blocked(r: dict) -> bool:
    """A blocked rep as the plugin logs it: at least one trace, none clear."""
    return r.get("result") == BLOCKED and _n(r.get("sight_n")) and r["sight_n"] >= 1 and r.get("sight_clear") == 0


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: every staged rep blocked with BLOCKED on its HUD, and a rep he hit the bot in had a clear trace."""
    staged = [r for r in reps if r.get("test_unseen")]
    clear = any((r.get("won") or r.get("dmg_dealt")) and _n(r.get("sight_clear")) and r["sight_clear"] >= 1 for r in reps)
    return [(STAGED, bool(staged) and all(blocked(r) and r.get("hud_result") == "BLOCKED" for r in staged) and clear)]


def judged(rs: list[dict]) -> list[dict]:
    """The rows without the blocked reps: they count as no rep, no fail."""
    return [r for r in rs if r.get("result") != BLOCKED]


def score(reps: list[dict]) -> dict:
    """"blocked": the reps the bot was never in his line of sight in."""
    return {"blocked": sum(r.get("result") == BLOCKED for r in reps)}
