"""The lineups drill's retests in its self-test (NadeDrill Retest.cs, review 1797596074: each spot
went blind miss -> marks land -> marks land -> next spot and was never thrown blind again).

A spot whose throws with the marks land twice in a row comes back RETEST_AFTER spots later (or
30 s after, once no other spot is left; coach.nadecomeback.RETEST_WAIT_S) for one blind throw from the spot: its row says "first":
false, "retest": true, "view": "blind", "level": "retest", never passed. It counts toward no
score (coach.nadescore: "retests" "2/3" apart) and moves no stage (coach.nadeplan.stage). One of a
lineup he had passed this session, with 2 others thrown since, is a counted first throw instead
(coach.nadeclosing): it is no row of these checks.
"""
from __future__ import annotations

RETEST_AFTER = 2   # the plugin's Tally.RetestAfter: other spots between


def spaced(rows: list[dict], i: int) -> bool:
    """Rows[i], a retest: RETEST_AFTER other spots were thrown since its lineup's last other row, or it
    came once no other spot was left (Retest.cs Due: waited, "wait_s", or overdue by RETEST_WAIT_S), or
    at the session's end, which takes a passed lineup's with no wait ("closing", coach.nadeclosing)."""
    from coach.nadecomeback import RETEST_WAIT_S
    label = rows[i].get("label")
    last = max((j for j in range(i) if rows[j].get("label") == label and not rows[j].get("retest")), default=None)
    t0, t1 = (rows[k].get("t") for k in (last or 0, i))
    return last is not None and (len({r.get("spot") for r in rows[last + 1:i] if r.get("label") != label}) >= RETEST_AFTER
                                 or rows[i].get("closing") or rows[i].get("wait_s") is not None or t0 is not None and t1 is not None and t1 - t0 >= RETEST_WAIT_S)


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's reps (those with "landed"), in order."""
    from coach import nadedrill, nadeplan
    every = [r for r in rows if r.get("retest") and r.get("level") == "retest" and not r.get("shown")]   # a comeback's blind one too
    rt = [i for i, r in enumerate(rows) if r.get("retest") and r.get("retest_why") not in ("left_on_misses", "lap", "wrong_call")]   # coach.nadecomeback, nadespare, nadewrongaim
    plain = [r for r in rows if not r.get("retest")]
    landed = sum(map(nadedrill.nadescore.clean, every))
    return [("a spot landed twice with the marks came back blind 2 spots later, a retest: not first, not passed",
             bool(rt) and all(not rows[i].get("first") and rows[i].get("view") == "blind" and rows[i].get("level") == "retest"
                              and not rows[i].get("passed") and spaced(rows, i) for i in rt)),
            ("the retests were scored apart, in no test or stage",
             bool(rt) and nadedrill.score(rows).get("retests") == f"{landed}/{len(every)}"
             and nadedrill.score(rows)["tried"] == nadedrill.score(plain)["tried"]
             and all(nadeplan.stage([r for r in rows if r.get("label") == rows[i].get("label")])
                     == nadeplan.stage([r for r in plain if r.get("label") == rows[i].get("label")]) for i in rt))]
