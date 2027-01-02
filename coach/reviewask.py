"""Claude headless, read-only, for the session, round and week reviews (coach.sessionreview, roundreview, reviewplan):
ask() sends a prompt of at most LIMIT bytes on stdin (fit) and returns the JSON object of its answer, or None with
why in WHY["error"]; failed() turns a failed review into an idea of its own.

A run stopped at the context cap is resumed once and answers from what it read: all eight session reviews of
2026-12-28..30 read their input and then whole source files (189-485 KB of them) past 170k, and ended with nothing.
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
# run only gets 170k, which bounds its time and cost, and ends with terminal_reason "hook_stopped" when it gets there.
# Then it is resumed once (--resume) and told to answer now. The same cap would block that prompt (the hook also runs on
# UserPromptSubmit: "context 4k >= 1k cap" in a probe), so the resume gets RESUME_CAP, the window of claude-opus-5-6
# (modelUsage.contextWindow 1000000, measured 2026-12-30, so there is room for the answer). Its arguments and
# environment are otherwise the first run's, so the prompt cache is read again, not rebuilt.
REVIEW_CAP = "170000"
RESUME_CAP = "1000000"
ANSWER_NOW = ("You are at the context limit of this review. Stop reading and use no more tools. Answer now, from what "
              "you have read so far, with the ONE JSON object the first message asked for and nothing else.")
# whole source files are what filled the 170k: said to every review run, outside the 15 KB prompt
SPARE = ("Do not read source files (.py, .cs) whole: Grep for the part you need and Read only those lines "
         "(offset, limit). Input files and stills you are told to read, you read as told.")


def fit(text: str) -> str:
    """`text` as a prompt of at most LIMIT bytes: a longer one keeps its start (the ask, the shape) and the whole
    of it goes to a file Claude reads (9 reviews failed 2026-12-17..19: a 155-163 KB prompt as one argument,
    over Linux's 128 KB, "Argument list too long", and the review just said "failed")."""
    raw = text.encode()
    if len(raw) <= LIMIT:
        return text
    (REVIEWS / "inputs").mkdir(parents=True, exist_ok=True)
    f = REVIEWS / "inputs" / f"{hashlib.sha1(raw).hexdigest()[:16]}.txt"  # nosemgrep: insecure-hash-algorithm-sha1 -- a content id or cache key, not security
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


def _claude(cap: str, prompt: str, *more: str) -> subprocess.CompletedProcess:
    """One headless, read-only claude run under context cap `cap`, `prompt` on stdin."""
    argv = [str(CLAUDE), "-p", "--output-format", "json", "--settings", json.dumps({"env": {"CC_CONTINUE_CAP": cap}}),
            "--append-system-prompt", SPARE, "--allowedTools", "Read", "Glob", "Grep",
            "--disallowedTools", "Edit", "Write", "Bash", "NotebookEdit", *more]
    return subprocess.run(argv, input=prompt, cwd=ROOT, capture_output=True, text=True, timeout=CLAUDE_S, check=False,
                          env={k: v for k, v in os.environ.items() if k not in DROP} | ENV)


def ask(text: str) -> dict | None:
    """Claude headless, read-only; the JSON object of its answer, or None (why: WHY["error"], with what it said
    when that holds no object). The prompt goes on stdin, at most LIMIT bytes (fit). A run the cap stopped is
    resumed once to answer."""
    WHY["error"] = None
    try:
        out = _claude(REVIEW_CAP, fit(text))
        j = json.loads(out.stdout)
        cut = j.get("terminal_reason") == "hook_stopped"
        if cut:
            out = _claude(RESUME_CAP, ANSWER_NOW, "--resume", j["session_id"])
            j = json.loads(out.stdout)
        res = j["result"]
        if "{" not in res or "}" not in res:
            how = f"{j.get('subtype')}, {j.get('num_turns')} turns" + (", resumed at the cap" if cut else "")
            WHY["error"] = (f"no JSON object in Claude's answer ({how}): "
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
    immediately"); the new plan, or None when that failure is queued already. Only the same id's open idea counts
    as queued (coach.ideas.same)."""
    from coach import plan
    f = REVIEWS / f"{i}.failed.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"source": f"{what} {i} failed", "drill_changes": [{
        "drill": plan.LANE, "title": f"Failed: {what} {i}",
        "why": f"{what} {i} got no answer from Claude: {error or 'no reason recorded'}",
        "change": f"Find why {what} {i} failed (the error above), fix the cause with a test, and rerun it so it "
                  "is done."}]}))
    try:
        p = plan.add(f)
    except (OSError, ValueError):
        return None
    return p if p["drill_changes"] else None
