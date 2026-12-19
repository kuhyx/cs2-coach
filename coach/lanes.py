"""How many session-review ideas the board task works on at once (kuhy, 2026-12-18: "I want this cs-2
coach to work on as many ideas in parallel as were most requested in one implement note after drill
analysis, for example 2026-12-18 peeks drill had "6" change ideas, find the one with most change ideas
and make it a new number for parallel implementations at once").

parallel(): the most drill changes any one review has (at least 1). count() reads the reviews
(coach.sessionreview.load) and is the one number behind the ideas task (coach.ideas: its prompt, its
nudge, the `list` header) and the bot e2e's test servers (coach.testserver.count), so every agent can
test side by side. lanes(): the open ideas by drill, oldest first: the order, several agents a lane.
"""
from __future__ import annotations

from coach.paths import main_root

# kuhy's reviews even from an agent's worktree (no data/ there: every e2e saw "all 1 test servers")
REVIEWS = main_root() / "data" / "reviews"

def parallel(reviews: list[dict]) -> int:
    """The most drill changes in any one review; 1 when no review has one."""
    return max([1] + [len((r.get("review") or {}).get("drill_changes") or []) for r in reviews])


def count() -> int:
    from coach import sessionreview as S  # it imports coach.ideas, which imports this module
    return parallel(S.load(REVIEWS))


def lanes(todo: list[dict]) -> dict[str, list[str]]:
    """The ideas' ids by drill (a lane), each lane oldest first, the lane with the oldest idea first."""
    out: dict[str, list[str]] = {}
    for c in todo:
        out.setdefault(str(c.get("drill")), []).append(str(c.get("id")))
    return out


def rules(n: int) -> str:
    """What the board task is told about working in parallel."""
    return (f"Work on {n} ideas at once, one fresh subagent (the Agent tool) each, every one in its own git "
            "worktree and branch (git worktree add) off a fresh origin/main, and each rebases on origin/main "
            f"right before its push (never force-push, never git stash). Keep all {n} busy while that many ideas "
            "are open: ideas of one drill run side by side too (kuhy, 2026-12-18: \"27 ideas left but only 4 "
            "agents are running\"). The lanes (one per drill, oldest first) only order the work: a free agent takes the oldest "
            "idea nobody has, from any lane. An idea that changes the very thing an idea in flight is changing (the "
            "same rule, HUD line or score) waits for it. Ship with tools/ship.py --deploy: it runs the e2e unlocked, then "
            "holds each deployed plugin's lock for the deploy and the push (the rebase and the e2e again too when "
            "the upstream changed that plugin meanwhile), so agents on one plugin take turns deploying and none "
            "undoes another's change; nothing staged, it ships the commits not pushed yet; resolve a rebase conflict, never drop the other "
            f"side. Bot e2e runs of all {n} agents go side by side (coach.testserver has {n} test servers).")
