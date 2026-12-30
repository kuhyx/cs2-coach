"""Book lineups thrown from one standing spot, drilled as a set (review 1797593309: from Xbox,
spot 30's blind throw reproduced spot 15's mid-doors smoke to 1.1 u; xbox, upper tunnels and
outside long have 3 each: he remembers a throw but not which call it belongs to).

Siblings: the same side and grenade, standing within NEAR of each other; a set is every lineup
linked so. coach.nadeplan.plan() serves a lineup under way with its siblings right after it, each
in its own stage, and never half a set. Each lineup of a set gets "set": {"from": where they
stand (the "From X" of its name, else of a sibling's: "Xbox"), "call": its callout in capitals,
"siblings": [{"label", "call", "land", "ang"}]}. The NadeDrill plugin (Sets.cs) shows "From Xbox:
CT SPAWN" and logs a missed first throw that burst on a sibling's target, or any missed blind throw
aimed at a sibling's angles (WrongAim.cs, coach.nadewrongaim), as "wrong_lineup".
"""
from __future__ import annotations

import math
import re

NEAR = 64.0   # units between two lineups' standing spots: one spot
FROM = re.compile(r"\bfrom (.+?)(?: \(|$)", re.I)   # "T Ct Spawn Smoke From Xbox (stand still, ...)": Xbox


def _near(a: dict, b: dict) -> bool:
    pa, pb = a.get("pos"), b.get("pos")
    return a.get("side") == b.get("side") and a["nade"] == b["nade"] and isinstance(pa, list) and isinstance(pb, list) \
        and math.dist(pa, pb) <= NEAR


def sets(ss: list[dict], near=_near) -> list[list[dict]]:
    """`ss`'s sets of 2 or more, each in `ss`'s order (`near`: linked; coach.nadeways: by landing)."""
    out, seen = [], set()
    for i in range(len(ss)):
        if i in seen:
            continue
        g, todo = [i], [i]
        seen.add(i)
        while todo:
            a = ss[todo.pop()]
            for j, b in enumerate(ss):
                if j not in seen and near(a, b):
                    seen.add(j)
                    g.append(j)
                    todo.append(j)
        if len(g) > 1:
            out.append([ss[j] for j in sorted(g)])
    return out


def _from(s: dict) -> str | None:
    m = FROM.search(s["label"])
    return m and m.group(1)[:1].upper() + m.group(1)[1:]


def call(s: dict) -> str:
    return str(s.get("callout") or s["label"]).upper()


def tags(ss: list[dict]) -> dict[str, dict]:
    """label -> its "set" (see the module), for each lineup of `ss` in a set."""
    out = {}
    for g in sets(ss):
        where = [_from(s) for s in g]
        common = next((w for w in where if w), "this spot")
        for s, w in zip(g, where):
            out[s["label"]] = {"from": w or common, "call": call(s),
                               "siblings": [{"label": o["label"], "call": call(o), "land": o["land"], "ang": o.get("ang")} for o in g if o is not s]}
    return out


def serve(going: list[dict], each: dict[str, dict], size: int) -> list[dict]:
    """The lineups under way (plan()'s order), each with its set's others right after it
    (`each`: label -> that lineup as plan() serves it; a sibling not in it waits: coach.nadeways);
    a set that does not fit in `size` waits."""
    pick: list[dict] = []
    have: set[str] = set()
    for x in going:
        if x["label"] in have:
            continue
        g = [x] + [each[o["label"]] for o in (x.get("set") or {}).get("siblings", []) if o["label"] in each]
        if len(pick) + len(g) <= size:
            pick += g
            have |= {y["label"] for y in g}
    return pick
