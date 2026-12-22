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
"""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from unittest import mock

from coach import drillchat, peekserver, serverdrills, testserver

PROBE = "e2e chat probe"   # DrillCore Chat.cs Probe
NOSESSION = "nosession"    # Chat.cs ProbeNoSession
REPLY = "e2e reply "   # Chat.cs ProbeReply: printed in chat, never on the HUD (it covered StrafeFlow's STOP cue)
WAIT_S = 20.0              # a probe line not taken by then: its checks fail, the run goes on
PLUGINS = Path("game/csgo/addons/counterstrikesharp/plugins")


def freshen(slot: testserver.Slot, built: str) -> None:
    """The live server's other drill plugins into the slot's tree: its copy of them is as old as its last sync
    (testserver.stamp), and the probe counts who answers among the plugins he really runs. Their build stamps
    go, so a later e2e of one of them builds its own again. The chat lines of the last e2e on this slot go too:
    each run logs its answers in its own temp dir, so the next one within drillchat.STALE_S answered them again
    ("e2e: another line"), drawn over StrafeFlow's STOP cue (2026-12-22)."""
    for d in serverdrills.DRILLS.values():
        for f in ("chat_in.jsonl", "chat_out.jsonl"):
            (testserver.root(slot) / "game" / "csgo" / d.plugin.lower() / f).unlink(missing_ok=True)
    src, dst = testserver.live() / PLUGINS, testserver.root(slot) / PLUGINS
    for name in {d.plugin for d in serverdrills.DRILLS.values()} - {built}:
        if (src / name).is_dir():
            (serverdrills.server_home() / "versions" / f"plugin-{slot.name}-{name}").unlink(missing_ok=True)
            shutil.copytree(src / name, dst / name, dirs_exist_ok=True)


def lines(sid: str) -> tuple[str, str]:
    return f"{PROBE} {sid}", f"{PROBE} {sid} {NOSESSION}"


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
            if json.dumps(text) in prompt:
                asked[i] += 1
                return reply(sid, i)
        return "e2e: another line"

    with mock.patch.object(drillchat, "ask", ask), mock.patch.object(drillchat, "LOG", tmp / "chat.jsonl"):
        drillchat.run_once()
        drillchat.run_once()
    return asked


def step(drill: str, a: dict, tmp: Path, say=print, now=time.time) -> None:
    """One e2e tick, from the boot on: say the next probe line once the last was taken (or WAIT_S), then
    have the watcher answer both."""
    sid = a.get("server")
    st = a.setdefault("chat", {"sent": 0, "at": 0.0, "asked": None})
    if not sid or st["asked"] is not None:
        return
    texts = lines(sid)
    if st["sent"]:
        text = texts[st["sent"] - 1]
        got = taken(text)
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
        st["asked"] = watched(sid, tmp)


def checks(drill: str, a: dict) -> list[tuple[str, bool]]:
    """Each probe line: taken by one plugin, acknowledged once, asked once, its reply printed once."""
    sid = a.get("server")
    if not sid:
        return [("his chat line reached exactly one Claude (the server never came up)", False)]
    (serverdrills.folder(drill) / "chat_probe").unlink(missing_ok=True)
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
    return out
