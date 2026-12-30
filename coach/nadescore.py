"""Which first throws of a lineups session test his memory (review 1797595598: its score 1 was
min(5, lands) over 10 first throws, 9 of them lineups he had never seen, thrown blind; "1" looked
close to the gate and was really 1/10, and a blind guess at a picture he has never seen is not
the skill the gate tests).

A first throw (not shown, not target_suspect: coach.nadedrill.score's "first") is a test only if
its lineup had reached "aim" or "call" before this session: the row's "stage", which the plugin
was given by coach.nadeplan.plan() at the session's start from nadeplan.stage() over his past
rows (NadeDrill's Taught.Check sends a never-landed one back to "learn" on load). Read off the
row, not off results.jsonl again at the end: a self-test's or a later re-score's past rows are
another server's. A row from before stages counts as "aim", as in nadeplan.stage().

landed_of_5 (the gate, 5/5) is the lands among the session's last LAST tests; the tests and all
first throws are told apart, "tests 1/1, all firsts 1/10". A first throw of a lineup still at
"learn" is a "preview": counted apart, never in the gate. With them his aim bias over the
session's last blind misses (coach.nadebias, "aim_bias").

Under LAST tests the session can't reach the gate (review 1797596074: a 5-minute session served
3 spots, so even 3/3 was short of 5/5 and "0/3" read like a score on it): "countable" false,
"why" "under 5 first throws", and its value neither passes the gate nor breaks its streak
(coach.today.gate_passed, app logic.dart gateStatus). The plugin's HUD says "first throws 3/5
needed" in place of the score until then (NadeDrill Tally.Score, the same tests).
A retest (NadeDrill Retest.cs, review 1797596074: a spot landed twice with the marks, thrown blind
again 2 spots later) is no first throw and no test: "retests" counts its lands apart, "2/3". One of a
lineup he passed this session with 2 others between is a test: its row is "first" (coach.nadeclosing).
A missed first throw of a lineup dropped as knife-edge this session is none either (coach.nadebad).
clean_of_5 is landed_of_5 counting only the centred lands (clean(), coach.nadeclean); not the gate.
"""
from __future__ import annotations

from coach import nadebad, nadebias, naderecall

TESTS = ("aim", "call")
LAST = 5
SHORT = f"under {LAST} first throws"


def tested(r: dict) -> bool:
    return (r.get("stage") or "aim") in TESTS


def clean(r: dict) -> bool:
    """A retest's land: centred only, an edge landing is none (coach.nadeedge, review 1797758181)."""
    return bool(r.get("landed")) and r.get("grade") != "edge"


def retests(reps: list[dict]) -> str | None:
    """"2/3": the retests' blind throws (not shown; a comeback's learn and hints rows are not one,
    NadeDrill Comeback.cs) landed centred (clean) of thrown; None without one."""
    rt = [r for r in reps if r.get("retest") and not r.get("shown") and r.get("level", "retest") == "retest"]
    return f"{sum(map(clean, rt))}/{len(rt)}" if rt else None


def firsts(reps: list[dict], first: list[dict]) -> dict:
    """`reps`: the session's throws; `first`: its counted first throws, oldest first."""
    first = nadebad.kept(reps, first)
    tests = [r for r in first if tested(r)]
    hit, all_hit = sum(bool(r["landed"]) for r in tests), sum(bool(r["landed"]) for r in first)
    preview = [r for r in reps if r.get("first") and not r.get("suspect") and not tested(r)]
    return {
        "landed_of_5": sum(bool(r["landed"]) for r in tests[-LAST:]) if tests else None,
        "clean_of_5": sum(map(clean, tests[-LAST:])) if tests else None,   # centred lands: coach.nadeclean
        "tests": len(tests), "tests_landed": hit, "preview": len(preview),
        "firsts": f"tests {hit}/{len(tests)}, all firsts {all_hit}/{len(first)}", "retests": retests(reps),
    } | ({"countable": True} if len(tests) >= LAST else {"countable": False, "why": SHORT}) \
        | nadebias.score(reps) | naderecall.score(first)
