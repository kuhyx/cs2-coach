"""Trade drill: after 2 held reps in a row, 2 semi-auto reps with a P250 (plugins/TradeDrill/TradeDrill.Scaffold.cs).

Review 1797770943: he held the CZ on 10 reps, always 100 ms between shots (the CZ's auto rate), 0 trades; in lap 4
he still held despite "NOT COUNTED: tap, don't hold", which never told him what went wrong. Now the held rep's line
names his gap ("HELD: 100 ms between shots, tap every 0.25 s"), and AFTER held reps in a row of a tap_far spot
(coach.tradetap) with the CZ serve that spot's next REPS reps with GUN, a semi-auto gun: each extra shot is a new
click. Those rows log "scaffold": true and "weapon" GUN; they don't count (coach.tradevoid.counted drops them: no
score, gate, ladder, park or lap), the spot stays for them, then the match weapon again. Self-test: TEST_AFTER held
rep arms it, any gun.
"""
from __future__ import annotations

from coach.tradeafk import AFK

AFTER = 2              # TradeDrill.Scaffold.cs ScaffoldAfter
TEST_AFTER = 1         # TestScaffoldAfter
REPS = 2               # ScaffoldReps
GUN = "weapon_p250"    # ScaffoldGun
CHECK = (f"{TEST_AFTER} held rep on a tap spot brought its next {REPS} reps with the P250, logged scaffold and not "
         "counted, the same spot, then its own gun again")


def score(reps: list[dict]) -> dict:
    """For the review: the scaffold reps and the trades in them."""
    sc = [r for r in reps if r.get("scaffold") is True]
    return {"scaffold_reps": len(sc), "scaffold_traded": sum(bool(r.get("traded")) for r in sc)}


def checks(rows: list[dict], after: int = TEST_AFTER) -> list[tuple[str, bool]]:
    """The self-test's scaffold over its rep rows (void and afk ones apart), Scaffold.cs's rule replayed: every row
    says "scaffold", true exactly while scaffold reps are left; those are on the arming row's spot with GUN, and
    that spot's next row has the arming row's gun again. At least one scaffold row."""
    rs = [r for r in rows if "result" in r and r["result"] not in ("void", AFK)]
    run: dict = {}
    back: dict = {}
    pend: list | None = None  # [spot, gun, reps left]
    ok, seen = bool(rs), 0
    for r in rs:
        sp = r.get("spot")
        ok &= r.get("scaffold") is (pend is not None)
        if pend is not None:
            ok &= sp == pend[0] and r.get("weapon") == GUN
            seen, run[sp], pend[2] = seen + 1, 0, pend[2] - 1
            if not pend[2]:
                back[pend[0]], pend = pend[1], None
            continue
        if sp in back:
            ok &= r.get("weapon") == back.pop(sp)
        run[sp] = run.get(sp, 0) + 1 if r.get("held") is True and r.get("tap_far") is True else 0
        if run[sp] >= after:
            run[sp], pend = 0, [sp, r.get("weapon"), REPS]
    return [(CHECK, ok and seen > 0)]
