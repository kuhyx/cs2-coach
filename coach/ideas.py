"""The drill changes session reviews suggest: no repeats, aware of the earlier ones, all worked off by ONE
todoImplementer task (kuhy, 2026-12-17: "make sure that reviews' implementation ideas do not duplicate
themselves and that they are aware of what previous improvement ideas came around so they are not
counterproductive, also I will probably accept all of them, make it so that all of those ideas
automatically get added and started to todoImplementer with model opus 5.5 and effort high"; then: "dont
make each of them a separate todoImplementer task because then we will get 80 of them... make one task
that just continues working until ALL of the ideas get implemented").

context(): the earlier ideas with their fate for the review prompt; dedupe(): a review's changes without
repeats of earlier ones or of each other. marks(): done and skipped come from commit messages ("[<id>]"
marks it done, a line "Skip [<id>]: why" skipped), on every branch, so a board task's worktree commit
counts at once. ensure() (after each review, and every 30 min: systemd/cs2-coach-ideas.timer): every idea is accepted; with
any left, the one task (data/ideas_task.json) gets a note of the new ones while its card is open, else a
new one starts (POST /api/new-task presses Start), pinned to Opus 5.5 (effort high is the board's default).
The task loops (kuhy: "pick oldest idea, work on it until completion, clear context, pick next idea ... until
ALL OF THEM are implemented"): `python -m coach.ideas next` gives the oldest idea left (new reviews add some
while it works), a fresh subagent implements it, then the next, until it prints NONE. Since 2026-12-18 that
many at once as the most ideas any one review had (coach.lanes: kuhy's "as many ideas in parallel as were most
requested in one implement note"), a lane per drill for the order, `next <drill>` for a lane.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.request
from typing import Any
from urllib.error import URLError

from coach import lanes
from coach.throwrule import THROWS
from coach.paths import ROOT

BOARD = "http://127.0.0.1:8786"
REPO = "kuhyx/cs2-coach"
MODEL = "claude-opus-5-5"
TASK = ROOT / "data" / "ideas_task.json"  # {"task": the board card, "told": the ideas it knows of}
LIST = f"cd {ROOT} && uv run --frozen python -m coach.ideas list"  # every idea left
NEXT = f"cd {ROOT} && uv run --frozen python -m coach.ideas next"  # the oldest one only (`next <drill>`: of a lane)
TITLE = ("Session-review ideas: implement them all, several at once (several per drill too), oldest first, "
         "a fresh subagent per idea, until none is left")
NONE = "No idea left: every one is done or skipped."
NUDGE_S = 2 * 3600  # a task stopped with ideas left: told to keep going at most this often
MAX_EARLIER = 150  # the oldest open ones go first: done, accepted and skipped ones always stay
SAME = 0.7  # word overlap of two titles of one drill that makes them one idea
ASK = ("EARLIER IDEAS: every drill change suggested before, with its fate (done: in the code now; accepted: "
       "queued; skipped: dropped). Do not suggest any of them again, and do not suggest a change that undoes "
       "or contradicts a done or accepted one: build on them, naming the id you build on.")


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2}


def same(a: dict, b: dict) -> bool:
    """One idea: the same drill and titles sharing most of their words."""
    if a.get("drill") != b.get("drill"):
        return False
    x, y = _words(a.get("title")), _words(b.get("title"))
    if not (x and y):  # a title of short words only: the same title
        return (a.get("title") or "").strip().lower() == (b.get("title") or "").strip().lower()
    return len(x & y) / min(len(x), len(y)) >= SAME


def marks() -> dict[str, str]:
    """'Done: <sha>' or 'Skipped (<sha>: <line>)' per change id named in a commit message, newest wins."""
    try:
        log = subprocess.run(["git", "-C", str(ROOT), "log", "--all", "--format=%h%x00%B%x1e"],
                             capture_output=True, text=True, check=False, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    out: dict[str, str] = {}
    for commit in log.split("\x1e"):
        sha, _, msg = commit.strip().partition("\x00")
        for ln in msg.splitlines():
            skip = ln.lstrip().lower().startswith("skip")
            for i in re.findall(r"\[(\d+-\d+)\]", ln):
                out.setdefault(i, f"Skipped ({sha}: {ln.strip()[:200]})" if skip else f"Done: {sha}")
    return out


def _fate(c: dict, done: dict[str, str]) -> str:
    i = c.get("id")
    if i in done and done[i].startswith("Done"):
        return "done"
    if c.get("choice") == "skip" or i in done:
        return "skipped"
    return "accepted" if c.get("choice") in ("implement", "change") else "open"


def _changes(reviews: list[dict], skip: str | None = None) -> list[dict]:
    """Every drill change of the reviews (newest first, as sessionreview.load() gives them), oldest first, then
    his round reviews' (coach.roundreview: kuhy, 2026-12-19, "taking them into consideration when devising drills?"),
    then the plans' (coach.plan: "can you make tdo implemetner implement its ideas automatically")."""
    from coach import plan, roundreview  # roundreview imports this module
    return [c for r in reversed(reviews) if r.get("id") != skip
            for c in ((r.get("review") or {}).get("drill_changes") or [])] + roundreview.changes(skip) + plan.changes()


def earlier(reviews: list[dict], done: dict[str, str], skip: str | None = None) -> list[dict]:
    """Every drill change of the reviews (oldest first, review `skip` left out) with its fate."""
    out = [{"id": c.get("id"), "drill": c.get("drill"), "title": c.get("title"), "fate": _fate(c, done),
            "change": (c.get("change") or "")[:200]} for c in _changes(reviews, skip)]
    drop = set([n for n, p in enumerate(out) if p["fate"] == "open"][:max(0, len(out) - MAX_EARLIER)])
    return [p for n, p in enumerate(out) if n not in drop]


def context(prior: list[dict]) -> str:
    return f"\n\n{ASK}\n" + json.dumps(prior, separators=(",", ":")) if prior else ""


def dedupe(changes: list[dict], prior: list[dict]) -> list[dict]:
    out: list[dict] = []
    for c in changes:
        if not any(same(c, p) for p in prior + out):
            out.append(c)
    return out


def left(reviews: list[dict], done: dict[str, str]) -> list[dict]:
    """The changes still to implement, oldest first."""
    return [c for c in _changes(reviews) if c.get("id") and _fate(c, done) in ("accepted", "open")]


def listing(todo: list[dict], first: bool = False, par: int = 1) -> str:
    """The list the board task works from (`first`: the oldest idea only): each idea in full, his note too."""
    out = [f"{len(todo)} ideas left, oldest first. Review files: {ROOT}/data/reviews/<review id>.json",
           f"Work {par} at once, a subagent each, several per lane too. Lanes (one per drill, oldest first): "
           + "; ".join(f"{d}: {', '.join(i)}" for d, i in lanes.lanes(todo).items()), ""]
    for c in todo[:1] if first else todo:
        out += [f"## [{c['id']}] {c.get('drill')}: {c.get('title')}", f"Change: {c.get('change')}",
                f"Why: {c.get('why')}"] + ([f"kuhy's note (it wins): {c['note']}"] if c.get("note") else []) \
            + [f"Builds on it: {a}" for a in c.get("also") or []] + [""]
    return "\n".join(out) if todo else NONE


def body(n: int, par: int = 1) -> str:
    return (f"Implement the session-review ideas for cs2-coach (drill changes kuhy accepted: he accepts every "
            f"one), {par} at once, oldest first within a lane, until ALL of them are done. {n} are open now. New "
            "reviews add ideas while you work, so never work from an old list: ask again each time.\n\n"
            f"{lanes.rules(par)}\n\nThe loop:\n1. `{LIST}` prints every idea left, grouped in lanes; "
            f"`{NEXT} <drill>` prints the oldest one of a lane.\n"
            "2. Hand each idea to a fresh subagent, so each idea starts on a clear context. "
            "Give it the idea's full text and the rules below. It works until the idea is complete: implemented, "
            "tested, committed and pushed.\n"
            "3. When one finishes (the commit marked its idea), give its lane the next idea, or the next free "
            "group, and go back to 1 for what is left.\n"
            "Stop only when it prints: " + NONE + "\n\n"
            "The rules for each idea: first check it against the code and the git log. An older idea may be done "
            "already, or undone or replaced by a later one; kuhy's own words (CLAUDE.md, commit messages) win. "
            "Then implement it with its tests (100 % coverage), commit and push, naming [<id>] in the commit "
            "message: that marks it done. An idea you drop gets a commit message line 'Skip [<id>]: why' (an "
            "empty commit is fine). " + HUD + " " + THROWS)


HUD = ("The HUD budget (kuhy, 2026-12-18: \"I get easily confused when I run them\"): a drill shows one instruction "
       "line and one result line (one word + one number) while he plays. An idea that adds something he must notice "
       "in game removes or replaces one; detail goes to the rows and the review, never another line or flash.")


def _state() -> dict:
    try:
        d = json.loads(TASK.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _call(path: str, token: str, body: dict | None = None) -> dict:
    """GET (no body) or POST a JSON body to the board."""
    req = urllib.request.Request(BOARD + path, data=None if body is None else json.dumps(body).encode(),
                                 method="GET" if body is None else "POST", headers={
                                     "Content-Type": "application/json", "Origin": BOARD,
                                     "X-Todoimpl-Token": token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"{}")


def token() -> str | None:
    """The board's CSRF token, from the meta tag of its page; None when the board is down."""
    try:
        with urllib.request.urlopen(BOARD + "/", timeout=10) as r:
            m = re.search(r'name="todoimpl-csrf" content="([^"]+)"', r.read().decode("utf-8", "replace"))
    except (OSError, URLError, ValueError):
        return None
    return m[1] if m else None


def _card(task: Any, tok: str) -> dict | None:
    """The task's card while it takes notes (an open card offers Send), else None: done, gone, or none yet."""
    if not task:
        return None
    try:
        card = _call(f"/api/task/{task}", tok).get("card") or {}
    except (OSError, URLError, ValueError):  # 404 for a card no longer on the board
        return None
    return card if any(a.get("id") == "send" for a in card.get("actions") or []) else None


def accept_all() -> None:
    """Every idea without his pick is accepted (he accepts them all); the queue file follows."""
    from coach import sessionreview as S  # it imports this module
    dec, now = S.decisions(), time.time()
    new = {c["id"]: {"choice": "implement", "note": "", "t": now}
           for c in _changes(S.load()) if c.get("id") and c["id"] not in dec}
    if new:
        S.DECISIONS.parent.mkdir(parents=True, exist_ok=True)
        S.DECISIONS.write_text(json.dumps(dec | new, indent=1))
        S.write_queue()


def ensure() -> str:
    """The one board task works on every idea left: 'none' left, 'told' (a note to the task: new ideas, or
    keep going once it stopped), 'started' (a new task), 'busy' (it knows them all, nudged lately) or
    'down' (the board, tried again next time)."""
    from coach import sessionreview as S
    accept_all()
    reviews = S.load()
    ids = [c["id"] for c in left(reviews, S._done())]
    if not ids:
        return "none"
    tok = token()
    if tok is None:
        return "down"
    st, par = _state(), lanes.parallel(reviews)
    card = _card(st.get("task"), tok)
    new = [i for i in ids if i not in (st.get("told") or [])]
    try:
        rested = card is not None and card.get("status") in ("finished", "needs_you")
        if card is not None and not new and not (rested and time.time() - st.get("t", 0) >= NUDGE_S):
            return "busy"  # at work and knows them all, or nudged lately
        if card is not None:
            _call(f"/api/task/{st['task']}/send", tok, {"text": (
                f"{len(ids)} ideas still open" + (f", new ones at the end of the list: {', '.join(new)}" if new
                                                  else "") +
                f". Keep going, {par} ideas at once (several of one drill too: keep all {par} busy), one fresh subagent per idea, "
                f"until `{NEXT}` prints: {NONE}")})
            how = "told"
        else:
            task = _call("/api/new-task", tok, {"repo": REPO, "title": TITLE, "body": body(len(ids), par)}).get("task")
            st["task"] = str((task.get("id") if isinstance(task, dict) else task) or "")
            if st["task"]:
                _call(f"/api/task/{st['task']}/model", tok, {"model": MODEL})
            how = "started"
    except (OSError, URLError, ValueError):
        return "down"
    TASK.parent.mkdir(parents=True, exist_ok=True)
    TASK.write_text(json.dumps(st | {"told": ids, "t": time.time()}, indent=1))
    return how


def main(argv: list[str] | None = None) -> int:
    """`list`: the ideas left; `next [drill]`: the oldest one (of that drill); none: ensure() and what it did."""
    args = argv if argv is not None else sys.argv[1:]
    if args[:1] in (["list"], ["next"]):
        from coach import roundreview, sessionreview as S
        reviews = S.load()
        todo = roundreview.also([c for c in left(reviews, S._done())  # with later round reviews' builds_on notes
                                 if args[0] == "list" or not args[1:] or c.get("drill") in args[1:]])
        print(listing(todo, first=args[0] == "next", par=lanes.parallel(reviews)))
    else:
        print(ensure())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
