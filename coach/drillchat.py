"""Claude answers what he writes in chat during a drill, and every message is kept.

kuhy, 2026-12-18: two "dear claude ..." lines in the utility drill's chat ("I am not sure who am I
supposed to flash", "I throw those flashes randomly ... I am not learning that by just repeating
those random throws") reached nobody. "claude should always react and make a note of what I wrote
in chat messages during drills"; "it would be cool if it also REPLIED to me when I write something".

The plugins (DrillCore Chat.cs) write each of his chat lines to <drill folder>/chat_in.jsonl (and a
row {"event": "chat"} the session review reads, REVIEW_ASK). This module, run beside the server
(start_unit(), from coach.peekserver.start; it stops with the server), asks Claude headless,
read-only, with the drill's rules, his HUD and his last reps, and writes the answer to
<folder>/chat_out.jsonl, which the plugin prints in his chat. Every message and its reply goes to
data/chat.jsonl: {"t", "drill", "session", "map", "text", "hud", "reply", "replied"}.

"Hints off" and the like switch a feature at once, without Claude (coach.drillswitch); else Claude may switch one itself
("set" in its answer), or hand a change no switch does to the builder (coach.chatideas), which starts on it right away
(kuhy, 2027-01-02: "make it so you CAN change the drill from this chat").

A line whose plugin had no session (map null) is answered about the live session's map and drill, in that
drill's folder (coach.chatlive); the reply row is {"text", "session", "drill"}.

Each line is answered once, however many watchers run: coach.chatlock holds a flock per line (session, t,
text) in data/chat_locks while Claude is asked, and the log is read again under it.

    python -m coach.drillchat            # answer what is waiting, once
    python -m coach.drillchat --watch    # keep answering (the unit)
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from coach import chatbug, chatideas, chatlive, chatlock, chatwords, claudegate, drillplan, drillswitch, serverdrills
from coach.paths import ROOT, main_root

# kuhy's checkout's log, from a worktree too: the watcher runs from whichever checkout started the server (the
# ideas task's worktrees do), and a worktree's own empty log made each new watcher answer his old lines again
# (kuhy, 2026-12-20, in the flash lineups drill: "why ... is claude still answering me about the trade problem":
# the trade drill's "test" of 10:19 was answered at 10:19, 10:41 and 10:56, printed by the loaded TradeDrill)
LOG = main_root() / "data" / "chat.jsonl"
DRILLS = ROOT / "drills" / "drills.json"
CLAUDE = Path.home() / ".local" / "bin" / "claude"
UNIT = "cs2-coach-drillchat.service"
SERVER_UNIT = "cs2-coach-peekserver.service"
CLAUDE_S = 180
POLL_S = 1.0
MAX_REPLY = 400   # characters: a few lines of his chat
ROWS = 30         # his last reps in the prompt
TALK = 4          # his last lines of this session and their replies in the prompt ("yes, do that")
WANTS = r"(?i)\b(turn|switch|off|remove|drop|disable|change|make|stop)\b"  # a problem he names with what to do about it
STALE_S = 300     # seconds: a line older than this when first seen is noted, not answered in his chat now
FALLBACK = "Noted for your session review. I could not answer right now."  # its first sentence fits the HUD
REVIEW_ASK = ("Rows with event 'chat': what he wrote to you in game chat. Say in 'improve' what it "
              "tells you; a drill problem he names is a drill_change. "
              + chatwords.REVIEW + chatbug.REVIEW + drillswitch.REVIEW)


def _jsonl(f: Path) -> list[dict]:
    try:
        lines = f.read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _append(f: Path, row: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as out:
        out.write(json.dumps(row) + "\n")


def key(m: dict) -> str:
    return f"{m.get('t')}|{m.get('text')}"


def pending() -> list[tuple[str, Path, dict]]:
    """(drill, its folder, message) for each chat line no reply has been logged for."""
    done = {key(r) for r in _jsonl(LOG)}
    out, seen = [], set()
    for d in serverdrills.DRILLS:
        f = serverdrills.folder(d)
        if f in seen:
            continue
        seen.add(f)
        out += [(d, f, m) for m in _jsonl(f / "chat_in.jsonl") if key(m) not in done and m.get("text")]
    return out


def how(drill: str) -> str:
    try:
        ds = drillplan.read(DRILLS)["drills"]
    except (OSError, ValueError, KeyError):
        return ""
    # the full rules: the shown "how" is one sentence (kuhy, 2026-12-19: "make ALL DESCRIPTIONS OF EVERYTHING ONE SENTENCE MAX")
    return next((d.get("rules") or d.get("how", "") for d in ds if d.get("id") == drill), "")


def on(m: dict) -> str:
    return f" on {m['map']}" if m.get("map") else " (no map is up on the server; do not say the map is None)"


def prompt(drill: str, m: dict, folder: Path | None = None) -> str:
    rows = [r for r in serverdrills.rows(drill, str(m.get("session"))) if r.get("event") != "chat"][-ROWS:]
    talk = [{"he": r.get("text"), "you": r.get("reply")} for r in _jsonl(LOG) if m.get("session") and r.get("session") == m["session"] and r.get("reply")][-TALK:]
    return (f"You are kuhy's CS2 coach. He is in the middle of the {drill} drill{on(m)} and just wrote "
            f"to you in game chat: {json.dumps(m.get('text'))}. His HUD said: {json.dumps(m.get('hud', ''))}. "
            f"How the drill works: {how(drill)} His last reps (the plugin's rows): {json.dumps(rows)}. You may "
            "read the repo (plugins/, coach/, drills/) to see how the drill really works, but he is waiting in the "
            f"game: be quick. What you two just said: {json.dumps(talk)}. You CAN change the drill, now: "
            + drillswitch.rule(drill, folder or serverdrills.folder(drill)) +
            "Your whole answer is one JSON object, nothing around it: {\"reply\": text, \"set\": {switch name: true or "
            "false}, \"change\": null or {\"title\", \"change\"}}. 'set': the switches he wants off or on; a feature he "
            "calls useless, stupid or annoying goes off. 'change': only when he asks for something no switch does; what "
            "to build, exact enough for a programmer, only what he asked for; it is built, tested and put into his "
            "running drill within the hour, and the reply says so. Never say something is noted for later when you can "
            "do it, and never promise what is in neither. 'reply' is printed as is in his game chat: plain text, no "
            f"markdown, at most {MAX_REPLY - 100} characters, direct and practical: what you changed, the answer to "
            "his question, or what to do right now. " + chatwords.RULE + chatbug.RULE)


def ask(text: str) -> str | None:
    """Claude headless, read-only; its answer, or None (also while paused: coach.claudegate)."""
    if claudegate.paused():
        return None
    try:
        out = subprocess.run([str(CLAUDE), "-p", text, "--output-format", "json",
                              "--allowedTools", "Read", "Glob", "Grep",
                              "--disallowedTools", "Edit", "Write", "Bash", "NotebookEdit"],
                             cwd=ROOT, capture_output=True, text=True, timeout=CLAUDE_S, check=False)
        res = json.loads(out.stdout)["result"]
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None
    return str(res).strip() or None


def parsed(res: str) -> dict:
    """Claude's {"reply", "set", "change"}; an answer that is no such object is the reply itself."""
    at = re.search(r"\{.*\}", res, re.S)
    try:
        d = json.loads(at[0]) if at else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or not str(d.get("reply") or "").strip():
        d = {"reply": res}
    return d | {"reply": " ".join(str(d["reply"]).split())[:MAX_REPLY]}


def act(drill: str, folder: Path, m: dict) -> tuple[str, dict]:
    """(the reply, the log row's note) for line `m`, its switches thrown and its change handed to the builder."""
    done = drillswitch.put(drill, folder, drillswitch.asked(drill, m.get("text")))
    if done:
        return drillswitch.said(done), {"set": done}
    bug = chatbug.take(serverdrills.rows(drill, str(m.get("session"))), m)  # a problem he names: logged, not argued
    if bug and not re.search(WANTS, str(m.get("text"))):
        return bug
    res = ask(prompt(drill, m, folder))
    if not res:
        return bug or (FALLBACK, {})
    d, note = parsed(res), dict(bug[1]) if bug else {}
    if done := drillswitch.put(drill, folder, d.get("set")):
        note["set"] = done
    if i := chatideas.add(drill, d.get("change"), str(m.get("text"))):
        note["idea"] = i
        chatideas.start()
    return d["reply"], note


def answer(drill: str, folder: Path, m: dict) -> str:
    """Claude's reply to `m` into his chat (the plugin prints chat_out.jsonl) and the log."""
    drill, folder, m = chatlive.resolve(drill, folder, m)  # the live session's map, not a copy's None
    reply, note = act(drill, folder, m)
    _append(folder / "chat_out.jsonl", {"text": reply, "session": m.get("session"), "drill": drill})
    _append(LOG, {**m, **note, "drill": drill, "reply": reply, "replied": time.time()})
    return reply


SAME_S = 2.0      # seconds: one line he wrote, as each loaded plugin passed it on


def one_each(waiting: list[tuple[str, Path, dict]], logged: list[dict] | None = None) -> tuple[list, list]:
    """(those to answer, the copies): every drill plugin is loaded, so each passes his line on
    (kuhy, 2026-12-19: "why is there 8 of you ... there should be exactly one claude session").
    One line is the same text within SAME_S; the drill with a session answers it. A copy that turns up
    after its line was answered (`logged`: the log's rows) is a copy too, never a second line."""
    keep: list[tuple[str, Path, dict]] = []
    copies: list[tuple[str, Path, dict]] = []
    for w in sorted(waiting, key=lambda w: (w[2].get("session") is None, float(w[2].get("t") or 0))):
        m = w[2]
        same = any(k.get("text") == m.get("text") and abs(float(k.get("t") or 0) - float(m.get("t") or 0)) <= SAME_S
                   for k in [k[2] for k in keep] + (logged or []))
        (copies if same else keep).append(w)
    return keep, copies


def stale(m: dict, now: float) -> bool:
    """`m` was written over STALE_S ago: a reply now would land in another drill, minutes later."""
    try:
        return now - float(m.get("t") or 0) > STALE_S
    except (TypeError, ValueError):
        return True


def once(m: dict, act: Callable[[], None]) -> bool:
    """`act` for line `m` unless some process has already: under the line's lock (coach.chatlock, in data/
    beside the log), and only if the log has no row for it yet (a watcher that got the lock after another
    finished). One chat line, one reply, however many watchers run."""
    with chatlock.locked(LOG.parent / "chat_locks", m) as got:
        if not got or key(m) in {key(r) for r in _jsonl(LOG)}:
            return False
        act()
        return True


def run_once(now: Callable[[], float] | None = None) -> int:
    now = now or time.time
    keep, copies = one_each(pending(), _jsonl(LOG))
    for d, _f, m in copies:  # logged, so never answered later
        once(m, lambda d=d, m=m: _append(LOG, {**m, "drill": d, "reply": None, "copy": True, "replied": now()}))
    fresh = 0
    # no words: noted, no answer (coach.chatwords). An old line: noted for his review (it reads chat rows), never sent
    # to his chat
    for d, f, m in keep:
        if not chatwords.has(m.get("text")):
            once(m, lambda d=d, m=m: _append(LOG, {**m, "drill": d, "reply": None, "wordless": True, "replied": now()}))
        elif stale(m, now()):
            once(m, lambda d=d, m=m: _append(LOG, {**m, "drill": d, "reply": None, "stale": True, "replied": now()}))
        else:
            fresh += once(m, lambda d=d, f=f, m=m: answer(d, f, m))
    return fresh


def watch(more: Callable[[], bool] = lambda: True, sleep: Callable[[float], None] = time.sleep) -> None:
    while more():
        run_once()
        sleep(POLL_S)


def start_unit() -> bool:
    """The watcher as a user unit bound to the server's: it stops when the server does."""
    subprocess.run(["systemctl", "--user", "stop", UNIT], check=False, capture_output=True)
    subprocess.run(["systemctl", "--user", "reset-failed", UNIT], check=False, capture_output=True)
    done = subprocess.run(["systemd-run", "--user", "--unit", UNIT, "--collect", "-p", f"BindsTo={SERVER_UNIT}",
                           "-p", f"After={SERVER_UNIT}", "-p", f"WorkingDirectory={ROOT}",
                           sys.executable, "-m", "coach.drillchat", "--watch"], check=False, capture_output=True)
    return done.returncode == 0


def main(argv: list[str] | None = None) -> int:
    if "--watch" in (sys.argv[1:] if argv is None else argv):
        watch()
        return 0
    print(f"answered {run_once()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
