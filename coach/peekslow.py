"""A late sighting counts as unseen for the marks; no shot on an AWP or Scout spot ends the rep early
(plugins/PeekReplay/PeekReplay.Slow.cs).

Review 1797684198: Upper Tunnel vs Bombsite B (AK vs AWP) ran out at 12.02 s twice with no shot from him; the
bot saw him at 11.89 s on one and never on the other, so neither was a timeout_unseen and no marks showed
(PeekReplay.Hint.cs, idea 1797596495-1); the next rep he was lost again without a shot. Now the marks rule
(coach.peektest.hints) takes unseen(): a timeout_unseen, a TIMEOUT_SLOW, or a timeout_noshot whose "saw_t" is
null or within LATE_S of its "secs". On a spot whose killer had an AWP or a Scout (SNIPERS) a rep with no shot
from him ends SLOW_EXTRA_S after the recorded death instead of 8 s (every recorded path is 4 s: 6 s, not 12),
TIMEOUT_SLOW, a miss that is no loss; its spot's next 2 reps show where the AWP stands. Every row logs
"slow_s", that cut-off in seconds into the replay (less a stop check's hold), on such a spot, else null.
The self-test's session has no AWP spot: once the two-bot rep logged its first target (coach.peekother) the next rep staged
for nothing else gets TEST_SLOW_S, until one ended TIMEOUT_SLOW.
"""
from __future__ import annotations

TIMEOUT_SLOW = "timeout_slow"
LATE_S = 0.5         # PeekReplay.Slow.cs LateS
SLOW_EXTRA_S = 2.0   # SlowExtraS
TEST_SLOW_S = 1.0    # TestSlowS: the staged rep's cut-off
SNIPERS = ("weapon_awp", "weapon_ssg08")  # coach.peekexpose.SNIPERS
LOGGED = "every rep logs slow_s, the no-shot cut-off, on an AWP or Scout spot (and the staged rep), else null"
RULE = f"a rep ended {TIMEOUT_SLOW} only with no shot from him and a slow_s, never counted"
STAGED = f"the staged rep, with no shot by {TEST_SLOW_S:g} s, ended {TIMEOUT_SLOW}"


def unseen(r: dict) -> bool:
    """The marks rule's unseen rep (Model.cs Progress.Record's `unseen`): he never got to the fight."""
    res, saw, secs = r.get("result"), r.get("saw_t"), r.get("secs")
    return res in ("timeout_unseen", TIMEOUT_SLOW) or res == "timeout_noshot" and (
        saw is None or isinstance(secs, (int, float)) and saw > secs - LATE_S)


def _logged(r: dict) -> bool:
    s = r.get("slow_s")
    if r.get("killer_weapon") in SNIPERS:
        return isinstance(s, (int, float)) and s > 0
    return "slow_s" in r and s in (None, TEST_SLOW_S)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    slow = [r for r in reps if r.get("result") == TIMEOUT_SLOW]
    return [(LOGGED, bool(reps) and all(_logged(r) for r in reps)),
            (RULE, bool(reps) and all(r.get("shots") == 0 and r.get("slow_s") is not None and r.get("counted") is False for r in slow)),
            (STAGED, any(r.get("slow_s") == TEST_SLOW_S and r.get("killer_weapon") not in SNIPERS for r in slow))]
