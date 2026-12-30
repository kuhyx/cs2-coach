"""A landed throw ends "target suspect" (NadeDrill SuspectLift.cs): once his throw lands within
nadesuspect.NEAR of a suspect target, that target is where his throws burst, so that throw and the
later ones of the session count. CT Spawn from Tetris stayed suspect for all 13 throws of session
1798456034, its pass and its blind retest (6.7 u) too, though his 3rd burst 3.9 u off. The plugin
logs "suspect_cleared" and "suspect": false from that throw on; lift() reads older rows, which
have neither, the same way. Misses before the lifting throw stay out."""
from __future__ import annotations

from coach.nadesuspect import NEAR

TEST = " (suspect lifted) (learn)"   # the self-test's copy (SuspectLift.cs's LiftTest)


def lifts(r: dict) -> bool:
    """This throw proves its lineup's target."""
    dist = r.get("dist")
    return r.get("suspect_cleared") is True or (r.get("landed") is True and isinstance(dist, (int, float)) and dist <= NEAR)


def lift(rows: list[dict]) -> list[dict]:
    """`rows` (oldest first), a suspect lineup's from its session's lifting throw on not suspect."""
    proven, out = set(), []
    for r in rows:
        key = (r.get("session"), r.get("label"))
        if lifts(r):
            proven.add(key)
        out.append(r | {"suspect": False} if r.get("suspect") and key in proven else r)
    return out


def stage(ss: list[dict]) -> list[dict]:
    """TEST: a copy of the first spot, in no set, at learn, staged target_suspect."""
    return [{k: v for k, v in s.items() if k not in ("set", "recall", "recall_n")}
            | {"label": s["label"] + TEST, "stage": "learn", "target_suspect": True} for s in ss[:1]]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    ours = [r for r in rows if str(r.get("label")).endswith(TEST)]
    cleared = [r.get("suspect_cleared") for r in ours]
    return [(f"a suspect lineup's first landed throw lifted it: no throw of it suspect, then passed, then counted ({len(ours)} throws)",
             bool(ours) and ours[0].get("landed") is True and cleared == [True] + [False] * (len(ours) - 1)
             and all(r.get("suspect") is False for r in ours) and any(r.get("passed") for r in ours)
             and any(r.get("first") and r.get("promoted") for r in ours)),
            ("no other lineup's row said suspect_cleared",
             all(r.get("suspect_cleared") is False for r in rows if not str(r.get("label")).endswith(TEST) and "suspect" in r))]
