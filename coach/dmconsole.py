"""Rule DM's console: what the lock's strip no longer says goes here (review 1797840367: the strip
joined the gun warning, the map target, the fault, video and demo with " · ", up to five at
once, against kuhy's one-sentence rule). coach.dmhint shows one message; between maps it says
"Queue now" alone and once() writes the block's maps, minutes and kill rates here, "Between maps:
Map 5/9 · 44/72 min · Kill rate: counter 31 %, release 18 %, still 0 %, moving 12 %", and so the session's
tallies that rank under the map target ("Not your gun (knife): 1 kills not counted").

His console is data/dmstrip.log, the DM strip's own (coach.dmstripstart: Valve's DM runs no
plugin of ours, so the CS2 console is out of reach), each line "HH:MM:SS text". The review gets
the same numbers from the session's evidence (rules["maps"], active_min, the kill rates, the
checks). Each text is written once per session (the app and the lock both poll the hint):
data/dmconsole.json keeps the session's start and what it said.
"""
from __future__ import annotations

import fcntl
import json
import time

from coach.dmstripstart import LOG
from coach.paths import ROOT

STATE = ROOT / "data" / "dmconsole.json"


def once(a: dict, text: str | None) -> None:
    """`text` on his console, unless this session already said it (None: nothing)."""
    if not text:
        return
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with STATE.with_suffix(".lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            s = json.loads(STATE.read_text())
        except (OSError, json.JSONDecodeError):
            s = {}
        if s.get("started") != a.get("started"):
            s = {"started": a.get("started"), "said": []}
        if text in s["said"]:
            return
        s["said"].append(text)
        STATE.write_text(json.dumps(s))
    try:
        with LOG.open("a") as log:
            log.write(f"{time.strftime('%H:%M:%S')} {text}\n")
    except OSError:
        pass  # no console is no reason to lose the hint
