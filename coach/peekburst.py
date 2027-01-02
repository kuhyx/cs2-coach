"""The peek drill scores the whole burst, not just the first shot (plugins/PeekReplay/PeekReplay.Burst.cs).

Round review 1797709033583 (round 7): still at 15 u/s for a first shot 0.17 s before the P90's, then he moved
while still shooting and lost; FirstStop judged only the first shot, so such a rep read as a clean stop.
Every rep row logs "shot_speeds" (his speed at each shot), "burst_moving" (the shots after the first over the
spot's "limit") and "max_burst_speed" (the fastest of those, null: none). A "lost" rep, or a "won" one not
head first nor one shot, with burst_moving >= BURST_MOVING_MAX is MOVED_BURST: a loss, never counted, flashed
"STOPPED, THEN MOVED: 3 shots on the move, hold still for the burst". The self-test stages one rep, after the
exposed one, where the bot playing me is pushed after its first shot and its hits are told body ("test_burst").
Idea 1797709033592-0: any other win with a shot after the first over the limit (burst_moving 1+, a head-first
one too) is WON_FOLLOWUP: never counted, not a loss, flashed "shot 3 on the move (140 u/s): stay still for the
whole burst". Rows add "moving_shots" (= burst_moving) and "first_moving_shot_n" (1-based, null: none); score()
adds burst_moving_pct, the share of reps with a shot whose burst had any shot on the move.
score() also adds coach.peekcounter's counter-strafe share of stops from movement, an info check.
selftest() is the e2e's PeekReplay self-test: coach.peekrecent's checks, then these.
"""
from __future__ import annotations

from coach import (firststop, peekcounter, peekfollow, peeknear, peekrecent, peeksideways, peeksight, peektrigger,
                   peekvoid, peekwon)

MOVED_BURST = "moved_burst"
WON_FOLLOWUP = "won_moving_followup"
BURST_MOVING_MAX = 2  # PeekReplay.Burst.cs BurstMovingMax
LOGGED = ("every rep with a shot logs shot_speeds (one per shot), burst_moving (those after the first over the limit) "
          "and max_burst_speed")
RULE = (f"a lost rep, or a win not head first, was {MOVED_BURST} exactly when {BURST_MOVING_MAX}+ shots after the first "
        "moved; never counted; a win with any such shot was "
        f"{WON_FOLLOWUP} (not counted), and no other win had one")
STAGED = f"the staged rep, pushed after its first shot, ended {MOVED_BURST}, not counted"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _first(v: list, lim: float) -> int | None:
    return next((i + 1 for i, x in enumerate(v[1:], 1) if x > lim), None)


def _row(r: dict) -> bool:
    v, lim = r.get("shot_speeds"), r.get("limit") or 0
    if not isinstance(v, list) or len(v) != (r.get("shots") or 0) or not all(_num(x) for x in v):
        return False
    if r.get("moving_shots") != r.get("burst_moving") or r.get("first_moving_shot_n") != _first(v, lim):
        return False
    m = r.get("max_burst_speed")
    return r.get("burst_moving") == sum(x > lim for x in v[1:]) and (m is None if len(v) < 2 else m == max(v[1:]))


def _judged(r: dict) -> bool:
    """The rep would be judged on its burst: a loss by a kill, or a win not head first nor one shot."""
    return r.get("result") in ("lost", MOVED_BURST) and not r.get("won") or (
        r.get("won") is True and r.get("result") in ("won", MOVED_BURST) and not (r.get("head_first") or r.get("one_shot")))


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    shot = [r for r in reps if r.get("shots")]
    judged = [r for r in reps if _judged(r)]
    return [(LOGGED, bool(shot) and all(_row(r) for r in shot)),
            (RULE, bool(judged) and all((r["result"] == MOVED_BURST) is ((r.get("burst_moving") or 0) >= BURST_MOVING_MAX)
                                        for r in judged)
             and all(r.get("counted") is False and _judged(r) for r in reps if r.get("result") == MOVED_BURST)
             and all((r["result"] == WON_FOLLOWUP) is ((r.get("moving_shots") or 0) > 0)
                     for r in reps if r.get("result") in ("won", WON_FOLLOWUP))
             and all(r.get("counted") is False and r.get("won") is True for r in reps if r.get("result") == WON_FOLLOWUP)),
            (STAGED, any(r.get("test_burst") is True and r.get("result") == MOVED_BURST and r.get("counted") is False
                         for r in reps))]


def selftest(rows: list[dict], more_maps: bool = False) -> list[tuple[str, bool]]:
    """The self-test's checks on every row: coach.peekrecent's, then the burst's (STAGED needs a later lap)."""
    out = checks([r for r in rows if "result" in r])
    return [*peekrecent.checks(rows, more_maps=more_maps), *(out[:2] if more_maps else out),
            *peeknear.checks([r for r in rows if "result" in r]),  # near-miss stop fields (PeekReplay.Near.cs)
            *firststop.checks([r for r in rows if "result" in r]),  # the counter rule (FirstStop.cs)
            *([] if more_maps else peekvoid.checks(rows))]  # a chat voids the rep (PeekReplay.Chat.cs)


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """coach.peekfollow.score, and burst_moving_pct: the share of reps with a shot whose burst had a shot on the move."""
    shot = [r for r in rs if "result" in r and isinstance(r.get("moving_shots"), int)
            and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    g = peekfollow.score(rs, wins, slack) | {
        "burst_moving_pct": round(100 * sum(r["moving_shots"] > 0 for r in shot) / len(shot), 1) if shot else None} \
        | peeksight.score(rs, wins, slack) | peeknear.score(rs, wins, slack) | peektrigger.score(rs, wins, slack) \
        | peeksideways.score(rs, wins, slack)  # which side his first bullets pass (idea 1798877130-5)
    return g | peekcounter.of(g) | peekwon.score(rs, wins, slack, g)  # the gate metric, coach.peekwon
