"""What a server drill's start left to see, from outside the coach (review 1798830694: three starts
filed "no_join"; that the server saw no connection attempt at all had to be looked up by hand, and an
ignored join link and a refused connection read the same). Kept in the session's evidence:

  "menu_t"       the first GSI post with no map: CS2 was in its menu, or loading (every server drill)
  "server_saw"   no_join only: "nothing", "connecting" or "refused", from the server's console
  "server_line"  the console line that says why: the refusal, else the drop or the last attempt

Only a network peer counts: bots (fake=1) and GOTV have no handshake. The line formats are this engine's:
the attempts and the drop as a test server printed them (2027-01-01); "ConnectClient(" and the refusals from
libengine2.so's format strings, never seen printed. The command line is never stored, the password masked.
No console log, or an empty one: no "server_saw", as "nothing" would be a guess.
"""
from __future__ import annotations

import re
from pathlib import Path

KEYS = ("menu_t", "server_saw", "server_line")  # in coach.history.KEEP
ATTEMPT = re.compile(r"Accepting Steam Net connection|S2C_CHALLENGE|C2S_CONNECT|ConnectClient\(|::Connect\(.*fake=0")
REFUSED = re.compile(r"NETWORK_DISCONNECT_REJECT|Rejecting connection")
NAME = re.compile(r"::Connect\( name='(.*)', userid=\d+, fake=0")
NOT_HIM = ("'SourceTV'", "CommandLine", "sv_password")
LINE_MAX = 200
SAID = {"nothing": "saw nothing", "connecting": "saw you connecting", "refused": "refused you"}


def _clean(line: str) -> str:
    from coach import peekserver  # late: its imports reach coach.history, which imports this module
    try:
        pw = peekserver.SECRET.read_text().strip()
    except OSError:
        pw = ""
    return (line.replace(pw, "***") if pw else line).strip()[:LINE_MAX]


def server(text: str) -> dict:
    """"server_saw" and, unless "nothing", "server_line" of a server's console `text`."""
    lines = [x for x in text.splitlines() if not any(w in x for w in NOT_HIM)]
    if refused := [x for x in lines if REFUSED.search(x)]:
        return {"server_saw": "refused", "server_line": _clean(refused[-1])}
    tried = [x for x in lines if ATTEMPT.search(x)]
    if not tried:
        return {"server_saw": "nothing"}
    names = {m[1] for x in tried if (m := NAME.search(x))}
    dropped = [x for x in lines if any(f"Disconnect client '{n}' from server" in x for n in names)]
    return {"server_saw": "connecting", "server_line": _clean((dropped or tried)[-1])}


def facts(why: str, active: Path) -> dict:
    """The new evidence of the server drill session in `active` that ended as `why`."""
    from coach import history, peekserver  # late: history imports this module
    posts = history.load(active.with_name("active_samples.jsonl"))
    out = next(({"menu_t": round(s["t"], 1)} for s in posts if "map" in s and s["map"] is None and s.get("t")), {})
    if why != "no_join":
        return out
    try:
        text = peekserver.console_log().read_text(errors="replace")
    except OSError:
        return out
    return out | (server(text) if text.strip() else {})


def words(rec: dict) -> str:
    """The same for the one fixed line of a start that never got him in (coach.reviewgate)."""
    ev, out = rec.get("evidence") or {}, ""
    if (t := ev.get("menu_t")) and rec.get("started"):
        out += f", in the menu at {max(0.0, t - rec['started']):.0f} s"
    if said := SAID.get(ev.get("server_saw")):
        out += f", the server {said}"
    return out
