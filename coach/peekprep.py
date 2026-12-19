"""A Prep phase before the replay on nade spots (plugins/PeekReplay/PeekReplay.Prep.cs), [1797709033594-0].

Round review 1797709033594 (round 17): he died with a flashbang he never threw, the fifth review with unused
utility (rounds 5, 9, 18, 20, 17). Builds on coach.peeknadeuse (idea 1797709033577-0's nade spots). On a nade
spot the rep opens in Prep ("prep"): the killer is held at his path's start and never engages until the throw
starts the replay. Seen by the bot before a throw, or PREP_MAX_S with none, ends the rep NO_UTIL, a loss. A win
counts only if thrown and the rifle was up before the bot saw him ("rifle_before_seen"). Every row logs "prep",
"prep_s" (the Prep's length), "throw_to_peek_s" (the throw to his first sight of the bot) and "rifle_before_seen";
peeknadeuse's "throw_rearm_s" is the throw to the rifle, "nade_used" the throw. The self-test's first staged nade
rep throws nothing ("test_dry", NO_UTIL after PREP_MAX_S); the next one throws.
"""
from __future__ import annotations

NO_UTIL = "no_util"
PREP_MAX_S = 4.0  # Prep.cs PrepMaxS
FIELDS = ("prep", "prep_s", "throw_to_peek_s", "rifle_before_seen")
LOGGED = "every rep logs prep, prep_s (0 to 4 s on a Prep rep, else null), throw_to_peek_s and rifle_before_seen"
RULE = (f"a {NO_UTIL} rep was a Prep rep with nothing thrown, not counted; a counted Prep win was thrown "
        "with the rifle up before the bot saw him")
STAGED = f"the staged dry nade rep ended {NO_UTIL} after {PREP_MAX_S:.0f} s of Prep; a later staged one threw and went on"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _row(r: dict) -> bool:
    if not all(k in r for k in FIELDS) or not isinstance(r["prep"], bool):
        return False
    if not r["prep"]:
        return r["prep_s"] is None and r["rifle_before_seen"] is None
    return _num(r["prep_s"]) and 0 <= r["prep_s"] <= PREP_MAX_S + 0.1 and (r["throw_to_peek_s"] is None or _num(r["throw_to_peek_s"]))


def _ruled(r: dict) -> bool:
    if r.get("result") == NO_UTIL:
        return r.get("prep") is True and r.get("nade_used") is False and r.get("counted") is False
    return not (r.get("counted") is True and r.get("prep") is True
                and not (r.get("nade_used") is True and r.get("rifle_before_seen") is True))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "prep" in r]
    dry = next((i for i, r in enumerate(reps) if r.get("test_dry") is True), None)
    return [(LOGGED, bool(taken) and all(_row(r) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, dry is not None and reps[dry].get("result") == NO_UTIL and (reps[dry].get("prep_s") or 0) >= PREP_MAX_S - 0.1
             and any(r.get("test_nade") is True and r.get("nade_used") is True and r.get("prep") is True
                     and (r.get("prep_s") or 0) < PREP_MAX_S for r in reps[dry + 1:]))]
