"""The drill changes session reviews suggest: no repeats, aware of the earlier ones, and each sent on to
todoImplementer at once (kuhy, 2026-12-17: "make sure that reviews' implementation ideas do not duplicate
themselves and that they are aware of what previous improvement ideas came around so they are not
counterproductive, also I will probably accept all of them, make it so that all of those ideas
automatically get added and started to todoImplementer with model opus 5.5 and effort high").

context(): the earlier ideas with their fate for the review prompt (done: its [id] is in a commit message
or its queue entry says Done; skipped; accepted; open: never picked, from before every idea was); dedupe(): a
review's changes without repeats of earlier ones or of each other; send(): each new change as a task of
kuhy/cs2-coach on the board (POST /api/new-task presses Start), pinned to Opus 5.5 (effort high is the
board's default for every role), at most once per change (data/ideas_sent.json).
"""
from __future__ import annotations

import json
import re
import subprocess
import time
import urllib.request
from urllib.error import URLError

from coach.paths import ROOT

BOARD = "http://127.0.0.1:8786"
REPO = "kuhyx/cs2-coach"
MODEL = "claude-opus-5-5"
SENT = ROOT / "data" / "ideas_sent.json"
MAX_EARLIER = 150  # the oldest open ones go first: done, accepted and skipped ones always stay
SAME = 0.7  # word overlap of two titles of one drill that makes them one idea
ASK = ("EARLIER IDEAS: every drill change suggested before, with its fate (done: in the code now; accepted: "
       "queued; skipped: he said no). Do not suggest any of them again, and do not suggest a change that undoes "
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


def shipped() -> set[str]:
    """The change ids named in the repo's commit messages (a board task commits as "[<id>] ...")."""
    try:
        log = subprocess.run(["git", "-C", str(ROOT), "log", "--format=%B"], capture_output=True, text=True,
                             check=False, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(re.findall(r"\[(\d+-\d+)\]", log))


def _fate(c: dict, done: dict[str, str], ship: set[str]) -> str:
    i = c.get("id")
    if i in ship or (i in done and done[i].startswith("Done")):
        return "done"
    if c.get("choice") == "skip" or i in done:
        return "skipped"
    return "accepted" if c.get("choice") in ("implement", "change") else "open"


def earlier(reviews: list[dict], done: dict[str, str], skip: str | None = None) -> list[dict]:
    """Every drill change of the reviews (oldest first, review `skip` left out) with its fate."""
    ship = shipped()
    out = [{"id": c.get("id"), "drill": c.get("drill"), "title": c.get("title"), "fate": _fate(c, done, ship),
            "change": (c.get("change") or "")[:200]}
           for r in reversed(reviews) if r.get("id") != skip
           for c in ((r.get("review") or {}).get("drill_changes") or [])]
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


def _sent() -> dict:
    try:
        d = json.loads(SENT.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _post(path: str, body: dict, token: str) -> dict:
    req = urllib.request.Request(BOARD + path, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "Origin": BOARD, "X-Todoimpl-Token": token})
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


def body(c: dict, review: str) -> str:
    """The task: data/ is not in git, so its files are named by their path in his checkout."""
    data = ROOT / "data"
    return (f"From the session review {review} ({data}/reviews/{review}.json, its video frames in "
            f"{data}/reviews/{review}/), drill change [{c['id']}], accepted by kuhy (every review idea is).\n\n"
            f"Change: {c.get('change')}\n\nWhy: {c.get('why')}\n\n"
            f"Name [{c['id']}] in the commit message: that marks it done for the next reviews (coach.ideas). "
            f"If you skip it, add a line 'Skipped (why)' under its entry in {data}/implement_queue.md.")


def send(review: str, changes: list[dict]) -> dict[str, str]:
    """Each change not sent before as a started board task pinned to Opus 5.5: {change id: task id}."""
    sent = _sent()
    todo = [c for c in changes if c.get("id") and c["id"] not in sent]
    tok = token() if todo else None
    out: dict[str, str] = {}
    for c in todo if tok else []:
        try:
            r = _post("/api/new-task", {"repo": REPO, "title": f"{c.get('drill')}: {c.get('title')}"[:200],
                                        "body": body(c, review)[:15000]}, tok)
            task = r.get("task")
            task = str((task.get("id") if isinstance(task, dict) else task) or "")
            if task:
                _post(f"/api/task/{task}/model", {"model": MODEL}, tok)
        except (OSError, URLError, ValueError):
            continue
        out[c["id"]] = task
        sent[c["id"]] = {"task": task, "t": time.time()}
        SENT.parent.mkdir(parents=True, exist_ok=True)
        SENT.write_text(json.dumps(sent, indent=1))
    return out
