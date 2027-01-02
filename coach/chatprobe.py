"""The bot e2e's chat test: exactly one Claude answers his chat line, on a real server with every drill plugin loaded.

kuhy, 2026-12-20, the third time: "I WANT EXACTLY ONE ALWAYS ... write a message to claude on drill server and we
get a response FROM EXACTLY ONE (1) CLAUDE", then "figure out a fully automatic way of testing it". An agent can't
type into his client, so the test bot that plays him says it: tools/peekserver/e2e.py drops a line in the drill's
chat_probe file while the reps run, and the plugin (DrillCore Chat.cs Probed) has the bot `say` it, which every
loaded plugin's say listener hears. Two lines:
  1. "e2e chat probe <session>": the drill with the session takes it at once (the claim file), no other.
  2. "... nosession": every plugin takes the no-session way (the claim a frame later), as when he writes
     with no drill loaded: still exactly one, not none and not nine.
Then the watcher's own pass (coach.drillchat.run_once) runs twice, Claude stubbed: each line must be asked once and
its reply printed once. Counted: the chat_in.jsonl lines of every drill folder, the prompts, and the server
console's "chat: <line>" (logged by the plugin that took it) and "chat reply: <reply>".
Then (idea 1798457114-5) a lone backslash: in the rows once, passed on by nobody, and the reps go on. NadeDrill also
gets LONG, whose reply is the one that took two HUD lines: one line of it there, all of it in chat.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from pathlib import Path
from unittest import mock

from coach import chatwords, drillchat, drillswitch, peekserver, serverdrills, testserver

PROBE = "e2e chat probe"   # DrillCore Chat.cs Probe
NOSESSION = "nosession"    # Chat.cs ProbeNoSession
REPLY = "e2e reply "   # Chat.cs ProbeReply: printed in chat, never on the HUD (it covered StrafeFlow's STOP cue)
WORDLESS = "\\"           # a message with no words (coach.chatwords)
LONG = "long"              # the line whose reply goes on the HUD too: NadeDrill only, it covers a cue for 6 s
LONG_REPLY = ("Only a \"\\\" came through, so carry on. B Cut Off from Garden: feet still, no jump. Aim is very high, "
              "almost straight up. Settle the crosshair on the yellow cross, then left click.")
LONG_HUD = "Claude: Only a \"\\\" came through…"
WAIT_S = 20.0              # a probe line not taken by then: its checks fail, the run goes on
PLUGINS = Path("game/csgo/addons/counterstrikesharp/plugins")


def freshen(slot: testserver.Slot, built: str) -> None:
    """The live server's other drill plugins into the slot's tree: its copy of them is as old as its last sync
    (testserver.stamp), and the probe counts who answers among the plugins he really runs. Their build stamps
    go, so a later e2e of one of them builds its own again. The chat lines of the last e2e on this slot go too:
    each run logs its answers in its own temp dir, so the next one within drillchat.STALE_S answered them again
    ("e2e: another line"), drawn over StrafeFlow's STOP cue (2026-12-22). A killed run's last probe line too: the
    next run's bot said it, and the wordless one stood in its rows twice (2026-12-28)."""
    for d in serverdrills.DRILLS.values():
        for f in ("chat_in.jsonl", "chat_out.jsonl", "chat_probe", drillswitch.FILE):
            (testserver.root(slot) / "game" / "csgo" / d.plugin.lower() / f).unlink(missing_ok=True)
    src, dst = testserver.live() / PLUGINS, testserver.root(slot) / PLUGINS
    for name in {d.plugin for d in serverdrills.DRILLS.values()} - {built}:
        if (src / name).is_dir():
            (serverdrills.server_home() / "versions" / f"plugin-{slot.name}-{name}").unlink(missing_ok=True)
            shutil.copytree(src / name, dst / name, dirs_exist_ok=True)


def lines(sid: str) -> tuple[str, str]:
    return f"{PROBE} {sid}", f"{PROBE} {sid} {NOSESSION}"


def says(drill: str, sid: str) -> list[str]:
    """Every line the bot says, in order."""
    long = [f"{PROBE} {sid} {LONG}"] if serverdrills.DRILLS[drill].plugin == "NadeDrill" else []
    return [*lines(sid), WORDLESS, *long]


def noted(drill: str, sid: str) -> list[int]:
    """Where the wordless line stands in the session's rows."""
    return [i for i, r in enumerate(serverdrills.rows(drill, sid)) if r.get("event") == "chat" and r.get("text") == WORDLESS]


def reply(sid: str, i: int) -> str:
    return f"{REPLY}{i} {sid}"


def folders() -> list[Path]:
    """Every drill plugin's folder (each one is loaded on every server)."""
    return sorted({serverdrills.folder(d) for d in serverdrills.DRILLS})


def taken(text: str) -> list[Path]:
    """The folder of every plugin that passed `text` on, once per time it did."""
    return [f for f in folders() for m in drillchat._jsonl(f / "chat_in.jsonl") if m.get("text") == text]


def watched(sid: str, tmp: Path) -> list[int]:
    """The watcher's pass, twice, its log in `tmp`: how often Claude (stubbed) was asked about each line."""
    asked = [0, 0]

    def ask(prompt: str) -> str:
        for i, text in enumerate(lines(sid)):
            if f"wrote to you in game chat: {json.dumps(text)}" in prompt:  # not his earlier lines, further on in it
                asked[i] += 1
                return reply(sid, i)
        return LONG_REPLY if json.dumps(f"{PROBE} {sid} {LONG}") in prompt else "e2e: another line"

    with mock.patch.object(drillchat, "ask", ask), mock.patch.object(drillchat, "LOG", tmp / "chat.jsonl"):
        drillchat.run_once()
        drillchat.run_once()
    return asked


def step(drill: str, a: dict, tmp: Path, say=print, now=time.time) -> None:
    """One e2e tick, from the boot on: say the next probe line once the last was taken (or WAIT_S), then
    have the watcher answer them, in a thread: on a PC busy with its disk its two passes took about a minute,
    in which the run posted no GSI and reloaded and skipped nothing, so the !skip landed in a block (train59)."""
    sid = a.get("server")
    st = a.setdefault("chat", {"sent": 0, "at": 0.0, "asked": None})
    if not sid or "watcher" in st:
        return
    texts = says(drill, sid)
    if st["sent"]:
        text = texts[st["sent"] - 1]
        got = [serverdrills.folder(drill)] * len(noted(drill, sid)) if text == WORDLESS else taken(text)
        if not got and now() - st["at"] < WAIT_S:
            return
        say(f"chat probe: {text!r} taken by {len(got)} plugin(s) in {now() - st['at']:.1f} s: "
            f"{', '.join(f.name for f in got) or 'none'}")
    if st["sent"] < len(texts):
        probe = serverdrills.folder(drill) / "chat_probe"
        part = probe.with_suffix(".part")  # the plugin must never read half a line
        part.write_text(texts[st["sent"]] + "\n")
        part.replace(probe)
        st["sent"] += 1
        st["at"] = now()
    else:
        # a switch thrown live (Switch.cs), before the watcher: its two passes took 15 s on a busy PC, the session
        # ended meanwhile and the server stopped before it read a switch thrown after them (train57, 2027-01-02)
        (serverdrills.folder(drill) / drillswitch.FILE).write_text(json.dumps({"e2e": False}))
        st["watcher"] = threading.Thread(target=lambda: st.update(asked=watched(sid, tmp)), daemon=True)
        st["watcher"].start()


def checks(drill: str, a: dict) -> list[tuple[str, bool]]:
    """Each probe line: taken by one plugin, acknowledged once, asked once, its reply printed once."""
    sid = a.get("server")
    if not sid:
        return [("his chat line reached exactly one Claude (the server never came up)", False)]
    (serverdrills.folder(drill) / "chat_probe").unlink(missing_ok=True)
    watcher = (a.get("chat") or {}).get("watcher")
    if watcher:
        watcher.join()
    try:
        console = peekserver.console_log().read_text(errors="replace").splitlines()
    except OSError:
        console = []
    asked = (a.get("chat") or {}).get("asked") or [0, 0]

    def said(what: str) -> int:
        return sum(ln.rstrip().endswith(what) for ln in console)

    out = []
    for i, (text, way) in enumerate(zip(lines(sid), ("with a session", "no session's way"))):
        got = taken(text)
        who = got == [serverdrills.folder(drill)] if i == 0 else len(got) == 1
        out += [
            (f"his chat line, {way}: taken by exactly one drill" + (", the session's" if i == 0 else ", not none"), who),
            (f"his chat line, {way}: acknowledged once", said(f"chat: {text}") == 1),
            (f"his chat line, {way}: Claude asked exactly once, over two watcher passes", asked[i] == 1),
            (f"his chat line, {way}: Claude's reply printed once", said(f"chat reply: {reply(sid, i)}") == 1),
        ]
    at = noted(drill, sid)
    reps = [r for r in serverdrills.rows(drill, sid)[at[0]:] if not r.get("event")] if at else []
    out += [("a message with no words: noted once in the rows", len(at) == 1),
            ("a message with no words: no ack, no reply", bool(at) and not taken(WORDLESS)),
            (f"a message with no words: the reps go on by themselves ({len(reps)} after it)", len(reps) >= 2)]
    out.append(("a feature switched off from chat is off in the running drill", said("switched off: e2e") >= 1))
    if len(says(drill, sid)) > 3:
        out += [("a long reply: one line on the HUD", said(f"chat on the HUD: {LONG_HUD}") == 1 and len(LONG_HUD) <= chatwords.HUD),
                ("a long reply: all of it in his chat", said(f"chat reply: {LONG_REPLY}") == 1)]
    return out
