"""Utility drill: his last useful throw at a spot, shown to repeat.

Review 1797610889: after a useful try 1, try 2 was useful 4/18 times, no better than after a
wasted one (5/20). The drill put him back at the match start with only the match target, so
the throw that had just worked was lost. Now a spot's "best" is the release of his last
useful throw there (shown F8 throws not counted; best(), over every session's rows): where he
stood ("pos"), eye pitch and yaw, in the air, crouched, speed. The plugin (Repeat.cs) draws a
blue ring where he stood and a blue dot along his aim, and the rep's cue says "REPEAT: blue
ring, blue dot, same jump". A useful throw in the session becomes the spot's best at once.

Rows add "repeat" (the rep showed one), "rel_off" {"u", "dyaw", "dpitch"} (his release against
it), the release's "pos" and "release_t" (unix time of the release; coach.throwreview's frames).
score(): repeat_pct, the try-2 throws right after a useful try 1 at the spot that were useful.
"""
from __future__ import annotations

from itertools import pairwise

from coach import utilgap

REPEAT_PCT = 60.0   # the aim: a useful throw repeated this often (informational)
OFF = ("u", "dyaw", "dpitch")


def _pos(rel: object) -> bool:
    return isinstance(rel, dict) and isinstance(rel.get("pos"), list) and len(rel["pos"]) == 3


def best(spots: list[dict], rows: list[dict]) -> list[dict]:
    """Each spot with "best": the release of his last useful, not shown throw there (None: none)."""
    last: dict[tuple, dict] = {}
    for r in rows:
        if r.get("useful") and not r.get("shown") and _pos(r.get("release")):
            last[utilgap.key(r.get("label"), r.get("match"))] = r["release"]
    return [s | {"best": last.get(utilgap.key(s.get("label"), s.get("match")))} for s in spots]


def seed(rows: list[dict], spots: list[dict]) -> list[dict]:
    """The self-test's past (utilreact.seed) with releases at the spot's own place and angles,
    so its spot has a best from the first throw."""
    out = []
    for r in rows:
        s = next(s for s in spots if utilgap.key(s.get("label"), s.get("match")) == utilgap.key(r.get("label"), r.get("match")))
        out.append(r | {"release": {"speed": 0.0, "air": False, "duck": False, "pitch": s["ang"][0],
                                    "yaw": s["ang"][1], "pos": list(s["pos"])}})
    return out


def score(reps: list[dict]) -> dict:
    """repeat_tries: try-2 throws right after a useful try 1 at the same spot (neither shown);
    repeat_useful of them, repeat_pct."""
    after = [r for p, r in pairwise(reps)
             if p.get("try") == 1 and r.get("try") == 2 and p.get("spot") == r.get("spot")
             and p.get("useful") and not p.get("shown") and not r.get("shown")]
    good = sum(bool(r.get("useful")) for r in after)
    return {"repeat_tries": len(after), "repeat_useful": good,
            "repeat_pct": round(100 * good / len(after), 1) if after else None}


def shown_ok(throws: list[dict]) -> bool:
    """A spot shows a best from its first throw only if its run was up already (the self-test's
    seeded past), and from the throw after his first useful one there on; a shown one says how
    far off he was."""
    seeded: dict[object, bool] = {}
    has: set = set()
    for r in throws:
        k = r.get("spot")
        seeded.setdefault(k, (r.get("run") or 0) > 0)
        if bool(r.get("repeat")) != (seeded[k] or k in has):
            return False
        if r.get("repeat") and not (isinstance(r.get("rel_off"), dict) and all(x in r["rel_off"] for x in OFF)):
            return False
        if r.get("useful") and not r.get("shown"):
            has.add(k)
    return True


def checks(throws: list[dict]) -> list[tuple[str, bool]]:
    return [("every release says where he stood, and when",
             bool(throws) and all(_pos(r.get("release")) and isinstance(r.get("release_t"), (int, float))
                                  and 0 < r.get("t", 0) - r["release_t"] < 60 for r in throws)),
            ("a spot's last useful throw was shown to repeat, from then on",
             any(r.get("repeat") for r in throws) and shown_ok(throws))]
