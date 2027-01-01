"""Trade drill ladder: each spot starts slow, unless he trades it at full speed already (coach.tradefast) (plugins/TradeDrill/Model.cs Progress.Stage).

Review 1797606066: 1 trade in 29, 5 of the 10 losses with hits on the killer; one mistake ends the rep, so he
never got a trade to learn from. Stage 0 the killer holds SLOW_REACT_S after the cue, stage TOP his spot's
react_s (0.4 s, today's drill). A trade goes a stage up, DOWN non-trades in a row at a stage go one down. He
stays at 1 HP, no armor, on every stage (kuhy, 2026-12-17: "ALWAYS make me have LOWEST POSSIBLE HP"), so the
review's 100 HP stages are left out. Only TOP trades clear a spot and count in traded_pct (coach.tradedrill
score: "slow_traded" of "slow_reps" apart). Each rep row logs "stage" (a row without one: TOP, the old drill).
A session whose reps all lack it ran without the ladder (review 1797609176: a plugin build from before it, spot 9
cleared in 2 reps): its score says "no_ladder" (no_ladder()). Its reps still count at full speed, as they ran.
"""
from __future__ import annotations

TOP = 1                # full speed: the spot's react_s
DOWN = 3               # non-trades in a row at a stage that take it down
SLOW_REACT_S = 1.0     # stage 0: the killer holds this long after the cue
CHECK = "each spot started slow (stage 0; full speed with stage_from), a trade took it to full speed, and only full-speed trades cleared it"


def stage(r: dict) -> int:
    """A rep row's stage."""
    s = r.get("stage")
    return s if isinstance(s, int) else TOP


def no_ladder(reps: list[dict]) -> bool:
    """No rep row has a "stage": the plugin that ran them had no ladder."""
    return bool(reps) and not any("stage" in r for r in reps)


def full(reps: list[dict]) -> list[dict]:
    """The full-speed reps."""
    return [r for r in reps if stage(r) >= TOP]


def stages(reps: list[dict]) -> list[int]:
    """Each rep row's stage by the rule, a session's reps in order."""
    at: dict[object, int] = {}
    fails: dict[object, int] = {}
    out = []
    for r in reps:
        k = r.get("spot")
        s = at.setdefault(k, TOP if r.get("stage_from") else 0)
        out.append(s)
        if r.get("traded"):
            at[k], fails[k] = min(TOP, s + 1), 0
        elif (f := fails.get(k, 0) + 1) >= DOWN and s > 0:
            at[k], fails[k] = s - 1, 0
        else:
            fails[k] = f
    return out


def ladder_ok(reps: list[dict]) -> bool:
    """Every row's "stage" as the rule says, and every spot traded at full speed (the self-test clears all)."""
    want = stages(reps)
    spots = {r.get("spot") for r in reps}
    cleared = {r.get("spot") for r, s in zip(reps, want) if s == TOP and r.get("traded")}
    return bool(reps) and [r.get("stage") for r in reps] == want and cleared == spots
