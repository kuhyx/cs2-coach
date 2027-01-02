"""The prompts coach.ideas sends to its board task (text for a model, not for a screen)."""

from __future__ import annotations

from coach import lanes
from coach.hudrule import SENTENCE
from coach.throwrule import THROWS


def body(n: int, par: int, list_cmd: str, next_cmd: str, none: str) -> str:
    """The brief of the task that implements every idea left."""
    return (f"Implement the session-review ideas for cs2-coach (drill changes kuhy accepted: he accepts every "
            f"one), {par} at once, oldest first within a lane, until ALL of them are done. {n} are open now. New "
            "reviews add ideas while you work, so never work from an old list: ask again each time.\n\n"
            f"{lanes.rules(par)}\n\nThe loop:\n1. `{list_cmd}` prints every idea left, grouped in lanes; "
            f"`{next_cmd} <drill>` prints the oldest one of a lane.\n"
            "2. Hand each idea to a fresh subagent, so each idea starts on a clear context. "
            "Give it the idea's full text and the rules below. It works until the idea is complete: implemented, "
            "tested, committed and pushed.\n"
            "3. When one finishes (the commit marked its idea), give its lane the next idea, or the next free "
            "group, and go back to 1 for what is left.\n"
            "Stop only when it prints: " + none + "\n\n"
            "The rules for each idea: first check it against the code and the git log. An older idea may be done "
            "already, or undone or replaced by a later one; kuhy's own words (CLAUDE.md, commit messages) win. "
            "Then implement it with its tests (100 % coverage), commit and push, naming [<id>] in the commit "
            "message: on origin/main that marks it done. An idea you drop gets a commit message line 'Skip [<id>]: why' (an "
            "empty commit is fine). " + SENTENCE + " " + THROWS)


def keep_going(n: int, new: list[str], par: int, next_cmd: str, none: str, his: list[str] | None = None) -> str:
    """The note to a running task: new ideas, or keep going."""
    return (f"{n} ideas still open" + (f", new ones at the end of the list: {', '.join(new)}" if new else "") +
            f". Keep going, {par} ideas at once (several of one drill too: keep all {par} busy), one fresh subagent "
            f"per idea, until `{next_cmd}` prints: {none}" + first(his or []))


def first(his: list[str]) -> str:
    """What he asked for in game chat (coach.chatideas), still open: built before everything."""
    return (f" FIRST, before every other idea, at once and over the parallel limit: {', '.join(his)}. kuhy asked for it in game "
            "chat and is waiting for it in the drill: do exactly what he asked, nothing more." if his else "")
