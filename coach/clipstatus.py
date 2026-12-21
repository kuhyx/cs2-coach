"""Why a flagged round's POV clip is not there yet, and recording it now (kuhy, 2026-12-21: "Your view of
this round gets recorded in the background soon, how soon? when was the last recording attempt? why was it
not recorded now? I want a manual button to record the view of this round right now").

coach.roundclips runs every 30 min from a timer and used to say nothing: a match that failed
MAX_TRIES launches was skipped for good, and a pass that stepped aside (his CS2, a drill) left no trace.
Now each pass and each match's last attempt are kept in data/clips/ (last_pass.json, attempts.json), the
round's text says what is going on, and `record_now` starts a pass for its match at once."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from datetime import datetime

EVERY_S = 1800
RETRY_S = 6 * 3600  # a match benched after MAX_TRIES failed launches is tried again this long after the last
QUEUED_S = 120  # a "record now" the service has not picked up by then never started  # systemd/cs2-coach-clips.timer OnUnitActiveSec
UNIT = "cs2-coach-clips.service"
ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


class Refused(Exception):
    """A recording cannot start now; the message says why."""


def _work():
    from coach import roundclips  # noqa: PLC0415 - roundclips imports this module
    return roundclips.WORK


def _read(name: str) -> dict:
    try:
        d = json.loads((_work() / name).read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _write(name: str, d: dict) -> None:
    _work().mkdir(parents=True, exist_ok=True)
    (_work() / name).write_text(json.dumps(d))


def note(mid: str, result: str) -> None:
    """Match `mid`'s last launch, now: what came of it."""
    d = _read("attempts.json")
    d[mid] = {"at": time.time(), "result": result}
    _write("attempts.json", d)


def note_pass(result: str) -> None:
    """The timer's last pass, now: what it did (or why it stepped aside)."""
    _write("last_pass.json", {"at": time.time(), "result": result})


def priority() -> str | None:
    """The match he asked to record now (data/clips/now.json), recorded first."""
    return _read("now.json").get("id")


def clear_priority() -> None:
    (_work() / "now.json").unlink(missing_ok=True)


def rested(mid: str) -> bool:
    """A match that failed MAX_TRIES times is tried again RETRY_S after its last attempt (he lost a whole week of
    one match's clips to three failed launches in one night); one with no attempt on record has rested."""
    last = _read("attempts.json").get(mid)
    return not last or time.time() - last["at"] >= RETRY_S


class Tracker:
    """The running pass's stage: `say` what it does now, `done` one more step of `total`. Every call rewrites
    data/clips/progress.json, so the app (polling the coach) sees each step as it happens."""

    def __init__(self, ids: list[str], total: int, label: str = "Starting"):
        self.ids, self.total, self.finished, self.label, self.at = list(ids), max(total, 1), 0, label, 0.0
        self.put("running")

    def put(self, state: str) -> None:
        self.at = time.time()
        _write("progress.json", {"matches": self.ids, "state": state, "label": self.label, "done": self.finished,
                                 "total": self.total, "at": self.at, "pid": os.getpid()})

    def say(self, label: str, step: bool = False) -> None:
        """Now doing `label`; `step`: the step before it is finished."""
        self.finished = min(self.finished + step, self.total)
        self.label = label
        self.put("running")

    def beat(self, label: str) -> None:
        """The same step, a longer label (a wait counting its seconds); written at most every 2 s."""
        if time.time() - self.at >= 2:
            self.say(label)

    def end(self, label: str, state: str = "done") -> None:
        self.label = label
        self.finished = self.total if state == "done" else self.finished
        self.put(state)


def queue(mid: str) -> None:
    """`record_now` took the click: the service has not started yet."""
    _write("progress.json", {"matches": [mid], "state": "queued", "label": "Waiting for the recorder to start",
                             "done": 0, "total": 1, "at": time.time(), "pid": 0})


def end_pass(label: str) -> None:
    """The pass is over (or never began): a queued or running record of it is closed, whatever it said."""
    p = _read("progress.json")
    if p.get("state") in ("queued", "running"):
        _write("progress.json", p | {"state": "ended", "label": label, "at": time.time()})


def progress(mid: str) -> dict | None:
    """Match `mid`'s recording as it runs: {"label", "done", "total"}; None when none runs for it (or the job
    that wrote it is gone: a crash must not leave a bar that never moves)."""
    from coach import cliplock  # noqa: PLC0415
    p = _read("progress.json")
    if mid not in (p.get("matches") or []) or p.get("state") not in ("queued", "running"):
        return None
    at = p.get("at") or 0
    live = (time.time() - at < QUEUED_S) if p["state"] == "queued" else cliplock.holder() == p.get("pid")
    if not live:
        return None
    return {"label": p.get("label", ""), "done": p.get("done", 0), "total": p.get("total", 1), "since": at}


def _when(ts: float) -> str:
    t = datetime.fromtimestamp(ts)
    return t.strftime("%H:%M") if t.date() == datetime.now().date() else t.strftime("%b %-d %H:%M")


def text(mid: str, has_demo: bool = True) -> str:
    """What to tell him about match `mid`'s clips that are not recorded yet."""
    from coach import roundclips  # noqa: PLC0415
    if not has_demo:
        return "The match demo is not on disk, so this view cannot be recorded."
    last, run = _read("attempts.json").get(mid), _read("last_pass.json")
    tried = f"Last attempt for this match: {_when(last['at'])}, {last['result']}." if last else \
        "No attempt for this match is on record."
    if roundclips._fails().get(mid, 0) >= roundclips.MAX_TRIES:
        nxt = "at the next background pass" if rested(mid) else f"about {_when(last['at'] + RETRY_S)}"
        return f"Failed {roundclips.MAX_TRIES} times in a row, trying again {nxt}, or record it now. {tried}"
    if not run:
        return f"Waiting for the next background pass (every 30 min). {tried}"
    nxt = max(run["at"] + EVERY_S, time.time())
    return (f"Waiting for the next background pass, about {_when(nxt)} (every 30 min). "
            f"Last pass {_when(run['at'])}: {run['result']}. {tried}")


def record_now(mid: str) -> str:
    """Record match `mid`'s missing clips now: its failed tries are forgiven and a pass starts for it first.
    Refused (with the reason) when his CS2, a drill or another recording holds the machine."""
    from coach import cliplock, roundclips  # noqa: PLC0415
    from coach.clipwait import refuse  # noqa: PLC0415
    if not ID.match(mid) or not (roundclips.MATCHES / f"{mid}.json").is_file():
        raise Refused("no such match")
    if not (roundclips.DEMOS / f"{mid}.dem").is_file():
        raise Refused("the match demo is not on disk")
    if why := refuse():
        raise Refused(f"not now, {why}")
    if cliplock.recording() or (p := _read("progress.json")).get("state") == "queued" \
            and time.time() - p.get("at", 0) < QUEUED_S:
        raise Refused("a recording is already running")
    fails = roundclips._fails()
    fails.pop(mid, None)
    _write("fails.json", fails)
    _write("now.json", {"id": mid})
    queue(mid)
    subprocess.run(["systemctl", "--user", "start", "--no-block", UNIT], check=False, timeout=10)
    return "started"
