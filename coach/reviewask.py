"""Claude headless, read-only, for the session, round and week reviews (coach.sessionreview, roundreview, reviewplan):
ask() sends a prompt of at most LIMIT bytes on stdin (fit) and returns the JSON object of its answer, or None with
why in WHY["error"]; failed() turns a failed review into an idea of its own.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path

from coach.paths import ROOT

REVIEWS = ROOT / "data" / "reviews"
CLAUDE = Path.home() / ".local" / "bin" / "claude"
CLAUDE_S = 1200
LIMIT = 15000       # bytes: the most a prompt sends (kuhy, 2026-12-20: "NO LONGER than 15 KB"); the rest goes to a file
LINE = 400          # characters a line of that file: Read cuts long lines
WHY: dict = {"error": None}  # why the last ask() got nothing
# kuhy's context cap hook (CC_CONTINUE_CAP 120k in his Claude settings) stops a session at the cap and starts a new one
# from its handoff: review 1797606364 read its 254 KB input up to 123k, was stopped with no answer ("ValueError:
# substring not found") and a stray "Implement <handoff>" session went on in his checkout. CC_CONTINUE=0: never a new one;
# CC_CONTINUE_HANDOFF_DIR (set by a runner that started the review, e.g. todoImplementer) dropped: no handoff for it either.
# A Stop hook that answers for kuhy (manual_steps_stop: "Your reply gives kuhy manual steps") blocks the final reply of a
# run it takes for his, and the reply after that has no JSON (review 1797865499, rerun 2026-12-22: the JSON was in the
# blocked reply, the last one said "Manual steps already minimal."). Those hooks skip a headless run (hooks/lib/headless.py:
# CLAUDE_CODE_ENTRYPOINT "sdk-cli", the value of claude -p), but a run inherits "cli" from the shell that started it.
# headless() is also false while TODOIMPL_RUN_DIR is set (a todoImplementer card's run dir, which a shell of the agent has):
# the review run is not a card, so that variable goes too.
ENV = {"CC_CONTINUE": "0", "CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}
DROP = ("CC_CONTINUE_HANDOFF_DIR", "TODOIMPL_RUN_DIR")
# The cap still stops a review: the hook denies and ends the run at CC_CONTINUE_CAP, whatever CC_CONTINUE is, and the
# answer is empty (reviews 1797865499 and 1797866339, 2026-12-22: stopped at 133k and 126k, "no JSON object ... empty").
# The hook reads the cap from the settings env, which beats the process env, but a --settings env beats that. So this
# run only gets 170k: the model's window is 200k and one Read adds up to ~25k tokens, so no run passes the window.
REVIEW_CAP = "170000"
SETTINGS = json.dumps({"env": {"CC_CONTINUE_CAP": REVIEW_CAP}})


def fit(text: str) -> str:
    """`text` as a prompt of at most LIMIT bytes: a longer one keeps its start (the ask, the shape) and the whole
    of it goes to a file Claude reads (9 reviews failed 2026-12-17..19: a 155-163 KB prompt as one argument,
    over Linux's 128 KB, "Argument list too long", and the review just said "failed")."""
    raw = text.encode()
    if len(raw) <= LIMIT:
        return text
    (REVIEWS / "inputs").mkdir(parents=True, exist_ok=True)
    f = REVIEWS / "inputs" / f"{hashlib.sha1(raw).hexdigest()[:16]}.txt"
    lines = [ln[k:k + LINE] for ln in text.splitlines() for k in range(0, max(len(ln), 1), LINE)]
    f.write_text("\n".join(lines) + "\n")
    tail = (f"\n\n[CUT HERE. The whole input, this part too, is {f} ({len(raw)} bytes, {len(lines)} lines; long "
            "lines are broken every 400 characters). Read ALL of it, page by page (offset/limit), before you answer.]")
    return raw[:LIMIT - len(tail.encode()) - 8].decode("utf-8", "ignore") + tail


def first_object(res: str) -> dict:
    """The largest JSON object in Claude's answer, prose or braces around it or not (week plan 1797945237 failed
    2026-12-22: "Extra data: line 1 column 6067", the text from the first "{" to the last "}" held more than the
    object). Raises the first decode error when no "{" starts an object."""
    dec, best, err, i = json.JSONDecoder(), None, None, res.find("{")
    while i >= 0:
        try:
            o, end = dec.raw_decode(res, i)
        except ValueError as e:
            err, end = err or e, i + 1
        else:
            if isinstance(o, dict) and (best is None or end - i > best[1]):
                best = (o, end - i)
        i = res.find("{", end)
    if best is None:
        raise err or ValueError("no JSON object")
    return best[0]


def ask(text: str) -> dict | None:
    """Claude headless, read-only; the JSON object of its answer, or None (why: WHY["error"], with what it said
    when that holds no object). The prompt goes on stdin, at most LIMIT bytes (fit)."""
    WHY["error"] = None
    try:
        out = subprocess.run([str(CLAUDE), "-p", "--output-format", "json", "--settings", SETTINGS,
                              "--allowedTools", "Read", "Glob", "Grep",
                              "--disallowedTools", "Edit", "Write", "Bash", "NotebookEdit"],
                             input=fit(text), cwd=ROOT, capture_output=True, text=True, timeout=CLAUDE_S, check=False,
                             env={k: v for k, v in os.environ.items() if k not in DROP} | ENV)
        j = json.loads(out.stdout)
        res = j["result"]
        if "{" not in res or "}" not in res:
            WHY["error"] = (f"no JSON object in Claude's answer ({j.get('subtype')}, {j.get('num_turns')} turns): "
                            f"{(res or out.stderr).strip()[:300] or 'empty'}")
            return None
        r: dict = first_object(res)
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        WHY["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        return None
    return r  # "{...}" that parses is an object


def failed(i: str, what: str, error: str | None) -> dict | None:
    """A review that failed becomes an idea of its own (drill "review"), so the one todoImplementer task fixes it
    at once (kuhy, 2026-12-20: "if review EVER FAILS AGAIN this should be noted in todoImplementer and worked on
    immediately"); the new plan, or None when that failure is queued already."""
    from coach import plan
    f = REVIEWS / f"{i}.failed.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"source": f"{what} {i} failed", "drill_changes": [{
        "drill": plan.LANE, "title": f"{what} {i} failed: make it pass, then rerun it",
        "why": f"{what} {i} got no answer from Claude: {error or 'no reason recorded'}",
        "change": f"Find why {what} {i} failed (the error above), fix the cause with a test, and rerun it so it "
                  "is done."}]}))
    try:
        p = plan.add(f)
    except (OSError, ValueError):
        return None
    return p if p["drill_changes"] else None
