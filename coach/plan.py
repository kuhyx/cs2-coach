"""Planned ideas: a plan's actionable items join the review ideas (kuhy, 2026-12-19: "oyu will aps it where? can
you make tdo implemetner implement its ideas automatically same way as it does with improvmetns over dreill revie").

A plan (say reports/review-plan-<date>.md, Claude's read across his round reviews) lists its items in a JSON file:
{"source": str, "drill_changes": [{"drill", "title", "why", "change"}]} (or the bare list). `python -m coach.plan add
FILE` gives them fresh ids "<plan id>-<n>" (coach.ideas.marks reads "[<id>]" in a commit message as done), drops
repeats of every earlier idea (coach.ideas.same) and of each other, writes data/plans/<id>.json {"id", "made",
"source", "drill_changes"} and calls coach.ideas.ensure(). coach.ideas._changes reads them after the session and
round reviews', so they are deduped, accepted, laned and worked off by the one todoImplementer task like the
others. A mechanism item (the app's review screen, the flags, the guide) gets drill LANE ("review"): one lane of its
own (coach.lanes). data/ lives in kuhy's checkout (coach.paths.main_root), so a worktree finds it too.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from coach.paths import main_root

PLANS = main_root() / "data" / "plans"
LANE = "review"  # the drill value of an item that changes the review itself, not a drill
KEYS = ("drill", "title", "why", "change")


def load() -> list[dict]:
    """Every plan, oldest first; a file that is not a plan is left out."""
    out = []
    for f in sorted(PLANS.glob("*.json")) if PLANS.is_dir() else []:
        try:
            p = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(p, dict):
            out.append(p)
    return out


def changes() -> list[dict]:
    """The items of every plan, oldest first (coach.ideas._changes)."""
    return [c for p in load() for c in p.get("drill_changes") or [] if isinstance(c, dict)]


def stamp(plans: list[dict]) -> str:
    """A new plan's id: ms now, all digits, above every earlier plan's."""
    return str(max([int(time.time() * 1000)] + [int(p["id"]) + 1 for p in plans if str(p.get("id", "")).isdigit()]))


def items(raw: object) -> list[dict]:
    """The items of a plan file's JSON: each with its drill (LANE if none), title, why and change, as text."""
    rows = raw.get("drill_changes") if isinstance(raw, dict) else raw
    out = []
    for c in rows if isinstance(rows, list) else []:
        if isinstance(c, dict) and c.get("title") and c.get("change"):
            out.append({k: str(c.get(k) or "").strip() for k in KEYS} | {"drill": str(c.get("drill") or LANE).strip()})
    return out


def add(path: Path) -> dict:
    """Plan file `path` as a new plan (data/plans/<id>.json) of its items that no earlier idea has; nothing is
    written when none is new. ValueError: the file has no item."""
    from coach import ideas
    from coach import sessionreview as S  # it imports coach.ideas
    raw = json.loads(path.read_text())
    new = items(raw)
    if not new:
        raise ValueError(f"{path}: no drill_changes with a title and a change")
    new = ideas.dedupe(new, ideas.earlier(S.load(), S._done()))
    i = stamp(load())
    plan = {"id": i, "made": time.strftime("%Y-%m-%d %H:%M"),
            "source": str(raw.get("source") or path) if isinstance(raw, dict) else str(path),
            "drill_changes": [c | {"id": f"{i}-{n}"} for n, c in enumerate(new)]}
    if new:
        PLANS.mkdir(parents=True, exist_ok=True)
        (PLANS / f"{i}.json").write_text(json.dumps(plan, indent=1))
    return plan


def main(argv: list[str] | None = None) -> int:
    """`add FILE`: queue a plan's items, print their ids and what coach.ideas.ensure() did."""
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2 or args[0] != "add":
        print("usage: python -m coach.plan add FILE", file=sys.stderr)
        return 2
    from coach import ideas
    try:
        plan = add(Path(args[1]))
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    got = plan["drill_changes"]
    print(f"{len(got)} new: " + ", ".join(f"[{c['id']}] {c['drill']}: {c['title']}" for c in got) if got
          else "no new idea: every one is an earlier idea")
    print(ideas.ensure())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
