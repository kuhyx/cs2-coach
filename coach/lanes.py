"""How many session-review ideas the board task works on at once (kuhy, 2026-12-18: "I want this cs-2
coach to work on as many ideas in parallel as were most requested in one implement note after drill
analysis, for example 2026-12-18 peeks drill had "6" change ideas, find the one with most change ideas
and make it a new number for parallel implementations at once").

parallel(): the most drill changes any one review has (at least 1). count() reads the reviews
(coach.sessionreview.load) and is the one number behind the ideas task (coach.ideas: its prompt, its
nudge, the `list` header) and the bot e2e's test servers (coach.testserver.count), so every agent can
test side by side. lanes(): the open ideas by drill, oldest first, one lane per drill.
"""
from __future__ import annotations


def parallel(reviews: list[dict]) -> int:
    """The most drill changes in any one review; 1 when no review has one."""
    return max([1] + [len((r.get("review") or {}).get("drill_changes") or []) for r in reviews])


def count() -> int:
    from coach import sessionreview as S  # it imports coach.ideas, which imports this module
    return parallel(S.load())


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
            "right before its push (never force-push, never git stash). Group the ideas into lanes, one "
            "lane per drill or plugin: no two agents change the same plugin or drill at the same time, so "
            "ideas of one drill run one after the other in one lane, oldest first, and when a lane runs "
            "out its agent takes the next free group. An idea can touch another drill's plugin or shared "
            "code (DrillCore, coach/): it joins that lane, or waits for it to be free. Bot e2e runs of "
            f"all {n} agents can go side by side (coach.testserver has {n} test servers).")
