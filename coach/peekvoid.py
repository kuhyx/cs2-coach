"""A chat message voids the peek rep (plugins/PeekReplay/PeekReplay.Chat.cs), [1797867216-3].

Review 1797867216: his two chat lines came during spot 5; the rep just before the first ran 9 s with no input and
the next was a loss after 17 s idle, and both sat in that spot's history while he typed. Now the plugin, told by
DrillCore's Said, cancels a running rep with no result and drops a no-input rep that ended just before the line:
its row {"event": "void", "why": "chat", "running", "void_rep_gt", "void_label", "void_result"} names the dropped
rep by its "rep_gt". fold() (coach.serverdrills.rows) leaves that rep's result row out, so history, evidence,
the review and the pool read the session as the plugin's counts do. checks() is the e2e's (the self-test stages
one void 0.3 s into the rep after a plain loss or timeout).
"""
from __future__ import annotations

VOIDED = "a chat voids the rep: the running one is cancelled and a no-input one before it dropped (PeekReplay.Chat.cs)"
AGAIN = "after a void the dropped rep's row is gone and its spot comes again"


def _voids(rows: list[dict]) -> list[tuple[int, dict]]:
    return [(i, r) for i, r in enumerate(rows) if r.get("event") == "void" and r.get("void_rep_gt") is not None]


def fold(rows: list[dict]) -> list[dict]:
    """`rows` without the result rows a later void row names (same "rep_gt")."""
    if not (last := {v["void_rep_gt"]: i for i, v in _voids(rows)}):
        return rows
    return [r for i, r in enumerate(rows) if not ("result" in r and i < last.get(r.get("rep_gt"), -1))]


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """The e2e's, on the folded rows of the session: a staged void, its rep gone, the same spot next."""
    staged = [(i, v) for i, v in _voids(rows) if v.get("why") == "chat" and v.get("running")]
    gone = bool(staged)
    for i, v in staged:
        later = [r for r in rows[i:] if "result" in r]
        gone &= all(r.get("rep_gt") != v["void_rep_gt"] for r in rows if "result" in r) \
            and bool(later) and later[0].get("label") == v.get("void_label")
    return [(VOIDED, bool(staged)), (AGAIN, gone)]
