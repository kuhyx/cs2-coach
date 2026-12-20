"""A session review's input, small enough for Claude to read whole (coach.sessionreview).

Review 1797606364 (xhair, 254 rows) sent 254 KB: the rows 149 KB, the earlier ideas 75 KB. Claude read it page by
page up to 123k tokens of context, his context cap (120k) stopped it, and the review had no answer; peeks review
1797601701 was 504 KB. So the brief keeps at most BUDGET bytes: its largest lists, one by one, go to files of their
own in the review's folder (one item a line, for Grep or Read) and leave a summary in their place (each field's
mean, min and max, or its most common values); the earlier ideas keep this drill's own, the rest go to a file too.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from coach import changes, ideas

BUDGET = 40000      # bytes of the brief, about 17k tokens
PART = 2000         # a list under this stays where it is
IDEAS = 15000       # bytes of earlier ideas kept in the prompt in full
TOP = 5             # most common values a summary names
CUT = 60            # characters of a value it names
LINE = 2000         # Read cuts longer lines
KEEP = ("frames",)  # never moved: the stills Claude is asked to Read


def _size(x: object) -> int:
    return len(json.dumps(x, separators=(",", ":")).encode())


def _lists(x: object, path: tuple = ()) -> list[tuple[tuple, list]]:
    """Every list in `x` with its path of keys and indexes, the outer ones before theirs."""
    out: list[tuple[tuple, list]] = []
    items = x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ()
    if isinstance(x, list):
        out.append((path, x))
    for k, v in items:
        out += _lists(v, (*path, k))
    return out


def _field(vals: list) -> dict:
    nums = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if nums and len(nums) == len([v for v in vals if v is not None]):
        return {"n": len(nums), "mean": round(sum(nums) / len(nums), 3), "min": min(nums), "max": max(nums)}
    seen = Counter(v if isinstance(v, (str, bool)) or v is None else json.dumps(v)[:CUT] for v in vals)
    return {"n": len(vals), "distinct": len(seen), "top": [[str(v)[:CUT], c] for v, c in seen.most_common(TOP)]}


def summary(lst: list, f: Path) -> dict:
    """What stands in for a list moved to file `f`."""
    out: dict = {"moved_to": str(f), "n": len(lst),
                 "note": "every item is one JSON line of that file: Grep it or Read the part you need"}
    rows = [x for x in lst if isinstance(x, dict)]
    if rows and len(rows) == len(lst):
        keys = list(dict.fromkeys(k for r in rows for k in r))
        out["fields"] = {k: _field([r.get(k) for r in rows if k in r]) for k in keys}
    else:
        out |= {"first": [json.dumps(x)[:CUT * 4] for x in lst[:2]], "last": [json.dumps(x)[:CUT * 4] for x in lst[-2:]]}
    return out


def _write(f: Path, lst: list) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(x, separators=(",", ":"), default=str) for x in lst]
    f.write_text("\n".join(ln[k:k + LINE] for ln in lines for k in range(0, max(len(ln), 1), LINE)) + "\n")


def shrink(b: dict, folder: Path, budget: int = BUDGET) -> dict:
    """A copy of brief `b` of at most `budget` bytes, as far as moving its lists gets it: the largest first."""
    out: dict = json.loads(json.dumps(b, default=str))
    while _size(out) > budget:
        big = [(_size(v), p, v) for p, v in _lists(out) if p and p[0] not in KEEP and _size(v) >= PART]
        if not big:
            break
        _, path, lst = max(big, key=lambda t: t[0])
        f = folder / f"{'.'.join(map(str, path))}.jsonl"
        _write(f, lst)
        parent = out
        for k in path[:-1]:
            parent = parent[k]
        parent[path[-1]] = summary(lst, f)
    return out


def earlier(prior: list[dict], drill: str, folder: Path) -> str:
    """ideas.context: all of `prior` when it is small, else this drill's own ideas, the rest in a file to Grep."""
    if _size(prior) <= IDEAS:  # and the changes he rated down and had reverted (coach.changes), every time
        return ideas.context(prior) + changes.rejected()
    mine = [p for p in prior if drill in str(p.get("drill"))]
    rest = [p for p in prior if p not in mine]
    f = folder / "earlier_ideas.jsonl"
    _write(f, rest)
    return f"\n\n{ideas.ASK}\n" + json.dumps(mine, separators=(",", ":")) + (f"\nThe {len(rest)} earlier ideas of the other drills, one JSON line each: {f}. "
                                  "Grep it before you suggest a change that may touch another drill.") + changes.rejected()
