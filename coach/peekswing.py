"""Swing reps for the duels he lost while moving (plugins/PeekReplay/PeekReplay.Swing.cs), [1797710777-0].

Review 1797710777: 87.1 % of his first shots were still and 3.2 % counter-strafes, and he starts a rep where he
stood 4 s before his death, so he can simply hold the angle. But rounds 6, 7, 14, 16 and 17 say he lost those duels
shooting at 112 to 171 u/s: the drill never made him do the stop that killed him.
apply() reads his speed at his match first shot (the first shot of his last burst, coach.duelmath) and, over his
gun's limit, marks the spot "swing" (its speed, u/s): he starts SWING_BACK_S back along his own match path from
that shot (never past MIN_WALK_S before the killer's first shot), the killer's path and his own start there
(the frames before it are cut), and the plugin holds him frozen and the killer still for HOLD_S, then both go.
HUD budget: "SWING: tap, then click" is the one sentence before a swing rep (PeekReplay.Big.cs), no new line;
from TURN_DEG of "start_dyaw" (the killer's head against his start view, + LEFT) it is "Turn LEFT: 0/2" instead.
The clocks start when he is let go ([1798832836-2]; review 1798832836: the killer's reaction ran during the
freeze and he fired 0.33 s after it, and first sight was tick 0 with him 134° behind the view): the plugin
reacts to seeing or hearing him only after the hold, and logs his first sight (sight_gt: trigger_s, sight_dyaw)
only after it with the head within SCREEN_DEG of his view sideways. Rows without "start_dyaw" are from before.
On a swing spot a win counts only if its first shot was a counter-strafe (a key against his way within 0.15 s,
idea 1797518682-0): a still or released win is WON_NOCOUNTER, "WON, no counter-strafe: not counted"; a moving
one stays won_moving. The killer's sight is not traced: no map geometry
here, the start is just earlier on the path he walked.
Every row logs "swing" (bool), "swing_speed" (the demo speed, null on a spot that is none) and "swing_hold_s" (the
freeze, null likewise); a self-test row "test_counter": the staged swing spot has no keys, so once one swing win
was refused the next ones are told counter-strafed, or the spot (and lap 2) never clears.
"""
from __future__ import annotations

from coach import duelmath

WON_NOCOUNTER = "won_nocounter"
SWING_BACK_S = 1.5   # his start: this far back along his path from his match first shot
MIN_WALK_S = 0.5     # ...and at least this long before the killer's first shot
HOLD_S = 1.0         # PeekReplay.Swing.cs SwingHoldS: frozen (and the killer held) this long
TEST_SPEED = 150.0   # the staged swing spot's "demo speed"
FIELDS = ("swing", "swing_speed", "swing_hold_s")
LOGGED = "every rep logs swing, swing_speed and swing_hold_s: a swing spot's speed is over its limit, its freeze is held"
RULE = (f"a swing spot's win counted only on a counter-strafe, else {WON_NOCOUNTER} (not counted); "
        "no other spot had one")
CLOCK = "a swing rep's first sight came after the hold with the head on screen; its sentence said to turn from 45° on"
SCREEN_DEG = 50.0
TURN_DEG = 45.0
STAGED = f"a swing win without a counter-strafe ended {WON_NOCOUNTER}, then a counted one followed (the staged counter)"


def apply(s: dict, tr: dict) -> dict:
    """The replay spot `s` of trace `tr`, as a swing spot when he was moving at his first shot (else as it is)."""
    frames = tr.get("frames") or []
    mine = duelmath.burst(tr.get("my_shots") or [])
    if mine is None or len(frames) < 2 or duelmath.speed(frames, mine) <= duelmath.limit(s["me"]["weapon"]):
        return s
    return mark(s, mine, duelmath.speed(frames, mine))


def mark(s: dict, mine: float, speed: float) -> dict:
    """`s` as a swing spot: started SWING_BACK_S before `mine` (his first shot's time in the trace), or `s`
    if too little path is left from there."""
    cut = max(min(mine - SWING_BACK_S, s["engage_t"] - MIN_WALK_S), s["frames"][0][0])
    killer = [f for f in s["frames"] if f[0] >= cut]
    me = [f for f in s["me_frames"] if f[0] >= cut]
    if len(killer) < 2 or not me:
        return s
    _, x, y, z, yaw, pitch = me[0]
    return s | {"swing": round(speed, 1), "frames": killer, "me_frames": me,
                "me": s["me"] | {"pos": [x, y, z], "ang": [pitch, yaw]}}


def stage(spots: list[dict]) -> list[dict]:
    """The self-test's spots, the last one (when there are two) a swing spot as if he moved TEST_SPEED at its engage."""
    if len(spots) < 2 or not spots[-1].get("frames"):  # (a spot with no path stays as it is)
        return spots
    last = spots[-1]
    return [*spots[:-1], mark(last, last["engage_t"], TEST_SPEED)]


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _logged(r: dict) -> bool:
    if not all(k in r for k in FIELDS) or not isinstance(r["swing"], bool):
        return False
    if not r["swing"]:
        return r["swing_speed"] is None and r["swing_hold_s"] is None
    return _num(r["swing_speed"]) and r["swing_speed"] > (r.get("limit") or 0) \
        and _num(r["swing_hold_s"]) and r["swing_hold_s"] >= HOLD_S - 0.01


def _counter(r: dict) -> bool:
    return r.get("stop") == "counter" or r.get("test_counter") is True


def _ruled(r: dict) -> bool:  # (the refused rep itself may log test_counter: it is set for the next ones)
    if r.get("result") == WON_NOCOUNTER:
        return r.get("swing") is True and r.get("won") is True and r.get("counted") is False and r.get("stop") != "counter"
    if r.get("swing") is True and r.get("result") == "won":
        return _counter(r)
    return True


def _clocked(r: dict) -> bool:
    """A swing rep's clocks ([1798832836-2]): no sight before the hold was over or off his screen, and the
    sentence before it by its start angle."""
    start, hud, sight = r.get("start_dyaw"), r.get("swing_hud"), r.get("sight_gt")
    if not _num(start) or not isinstance(hud, str) or not _num(r.get("swing_hold_s")):
        return False
    turn = f"Turn {'LEFT' if start > 0 else 'RIGHT'}: "
    if not hud.startswith(turn if abs(start) >= TURN_DEG else "SWING: "):
        return False
    return sight is None or (sight - r["rep_gt"] >= r["swing_hold_s"] - 0.05 and abs(r["sight_dyaw"]) <= SCREEN_DEG)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    swung = [r for r in reps if r.get("swing") is True]
    refused = next((i for i, r in enumerate(reps) if r.get("result") == WON_NOCOUNTER), None)
    return [(LOGGED, bool(reps) and all(_logged(r) for r in reps) and bool(swung)),
            (RULE, bool(swung) and all(_ruled(r) for r in reps)
             and all(r.get("counted") is not True or _counter(r) for r in swung)),
            (CLOCK, bool(swung) and all(_clocked(r) for r in swung)),
            (STAGED, refused is not None and any(r.get("swing") is True and r.get("counted") is True and r.get("test_counter") is True
                                                 for r in reps[refused + 1:]))]
