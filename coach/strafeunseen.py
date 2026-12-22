"""Strafe drill: a timeout_unseen adds no weight, and a spot that keeps missing him is parked (StrafeDrill.Unseen.cs).

Review 1797772856: 4 of 35 reps (11 %) were timeout_unseen, he never saw the bot (spot 2, peeks 36 at 2383 u,
peeks 35, peeks 34), and every timeout added +2 weight, so the spots where the duel never happens came up more
often. The plugin now adds +2 only for a bad duel (lost, moving, timeout_alive, unfinished, parked, released),
nothing for a timeout_unseen, and after UNSEEN_N of them in a row at one spot parks it for the session (weight
0): a row {"event": "spot_unseen", "spot", "label", "dist", "seed", "peek"} and a line on his console, the HUD
unchanged. Each rep row has "unseen_n" (the spot's timeout_unseen reps in a row, this one too). score() adds
"unseen" (timeout_unseen reps) and "spots_unseen" (the parked spots: label and distance, for the seeding to fix
its sight point). The self-test keeps the bot out of sight at one plain spot UNSEEN_N times ("test_unseen").
Since idea 1797861631-0 (coach.strafeblocked) a "blocked" rep counts in the run too ("unseen_n").
"""
from __future__ import annotations

UNSEEN = "timeout_unseen"
UNSEENS = (UNSEEN, "blocked")  # coach.strafeblocked.BLOCKED
UNSEEN_N = 2  # Tally.UnseenN
PARKED = ("a spot unseen twice was parked: an unseen or blocked rep added no weight, the spot never drawn again "
          "(staged: the bot kept out of sight)")


def _run_ok(r: dict) -> bool:
    n = r.get("unseen_n")
    return isinstance(n, int) and not isinstance(n, bool) and (n >= 1 if r.get("result") in UNSEENS else n == 0)


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: its staged reps at one spot all timed out unseen (or blocked), the run counted up to UNSEEN_N, the
    weight did not rise between them, and the spot was not played again."""
    staged = [i for i, r in enumerate(reps) if r.get("test_unseen")]
    rows = [reps[i] for i in staged]
    spots = {r.get("spot") for r in rows}
    ok = (len(rows) == UNSEEN_N and len(spots) == 1 and all(r.get("result") in UNSEENS for r in rows)
          and [r.get("unseen_n") for r in rows] == list(range(1, UNSEEN_N + 1))
          and all((b.get("weight") or 0) <= (a.get("weight") or 0) for a, b in zip(rows, rows[1:]))
          and not any(r.get("spot") in spots for r in reps[staged[-1] + 1:]))
    return [(PARKED, ok and all(_run_ok(r) for r in reps if "unseen_n" in r))]


def score(rs: list[dict], reps: list[dict]) -> dict:
    """"unseen": the timeout_unseen reps; "spots_unseen": the spots parked for it ({spot, label, dist})."""
    return {"unseen": sum(r.get("result") == UNSEEN for r in reps),
            "spots_unseen": [{k: r.get(k) for k in ("spot", "label", "dist")} for r in rs if r.get("event") == "spot_unseen"]}
