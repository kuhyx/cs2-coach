"""The lineups drill's self-test: each special copy (coach.nadetest.test_stage) thrown only as often
as its checks need, its spot's "tries" (NadeDrill TestSpeed.cs: the spot moves on after that many
throws). e2e 2026-12-22: ~117 reps took ~210 s of play and filled the 16-min game-time budget within
1 %, a slow run timed up in its second blind lap; most were copies climbing the whole ladder or
missing on to a comeback that no check reads. A counted first miss keeps its next throw (its help and
its picture are read there, coach.nadehelp, nadepicture); the spots whose ladder, comeback, retest or
edge runs the checks read stay whole: the first, CLIMB, LEARN, NEVER, BOUNCE, the face flash, the edge
aim (and any copy not named here)."""
from __future__ import annotations

TRIES = {
    " (wrong lineup)": 2,   # nadetest.WRONG: its first throw's wrong_lineup, the picture after it
    " (suspect)": 3,        # nadetest.SUSPECT: stuck, then two misses with the marks (not left on misses)
    " (near miss)": 2,      # nadehelp.NEAR: the near miss, the aim for 1 s and the blue rings next (nadestand)
    " (rushed)": 4,         # naderush.RUSH: two rushed misses, each one's exact try after it
    " (held)": 3,           # nadeheld.HELD: stuck, the held jump, a big miss, its exact try
    " (wrong call)": 2,     # nadewrongcall.CALL: its wrong_lineup (the next laps' pair) and the picture
    " (self flash) (learn)": 7,   # nadeselfflash.SELF: a shown miss (nadeshown), then up to 2 blind bursts' self_blind_s
    " (own centre)": 5,     # nadecentre.TEST: 3 edge landings, then graded by their own centre
    " (exact land)": 3,     # nadeexact.TEST: a landing on the mark graded by its own burst, then an exact one
    " (wall) (learn)": 2,   # nademarks.WALL: its aim_at
    " (call nudge)": 2,   # nadenudge.TEST: its nudge call rep, then a plain call
    " refind)": 6,        # naderefind.LEFT, RIGHT: up to the second 3-second throw, the refind
}


def cap(spots: list[dict]) -> list[dict]:
    """`spots`, each special copy with its "tries"."""
    return [{**s, "tries": n} if (n := next((n for end, n in TRIES.items() if str(s.get("label")).endswith(end)), None)) else s
            for s in spots]
