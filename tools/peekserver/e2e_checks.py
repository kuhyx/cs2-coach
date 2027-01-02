"""tools/peekserver/e2e.py's checks of a finished session, its test demos, and the CS2 lock a run must
not run into (e2e_client.py too). Loaded by e2e.py, which puts the repo root on sys.path first."""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from coach import drillplan, gui_data, ledger, recording, serverdrills


def metric(drill: str) -> str:
    """The drill's metric in drills.json."""
    return next(d["metric"] for d in drillplan.read(gui_data.DRILLS)["drills"] if d["id"] == drill)


# a server drill off the plan keeps its plugin and its e2e: the metric its plugin scores (spray, kuhy 2026-12-20:
# Recoil Master in his own CS2 until he masters it; its SprayDrill server drill stays, its maps in "plugin_maps";
# xhair, kuhy 2026-12-30: the Workshop prefire course; XhairReplay stays, its e2e on its self-test's map)
OFF_PLAN = {"spray": "hits_first10", "xhair": "gate_runs"}


def off_plan(tmp: Path, drill: str) -> Path | None:
    """A drills.json in `tmp` whose `drill` (OFF_PLAN) plays on its server again, scored from its plugin's
    lines, as before it left the plan; None for a drill on the plan. Since 2026-12-20 its e2e started
    the console drill and never got a session (the commit of its move left the e2e out)."""
    p = drillplan.read(gui_data.DRILLS)
    d = next(d for d in p["drills"] if d["id"] == drill)
    if drill not in OFF_PLAN or d["launch"].get("server"):
        return None
    maps = d["launch"].get("plugin_maps") or [serverdrills.DRILLS[drill].selftest.map]  # type: ignore[union-attr]
    d |= {"score": "log", "metric": OFF_PLAN[drill], "launch": d["launch"] | {"server": True, "maps": maps}}
    (f := tmp / "drills.json").write_text(json.dumps(p))
    return f


def own_demos(since: float) -> list[Path]:
    """The GOTV demos a test session wrote (cs2test_*.dem) since `since`."""
    csgo = recording._csgo()
    return sorted(f for f in csgo.glob("cs2test_*.dem") if f.stat().st_mtime >= since) if csgo else []


def checks(drill: str, a: dict, tmp: Path, ended: bool, stopped: bool, demos: list[Path],
           more_maps: bool = False) -> list[tuple[str, bool]]:
    """What a finished, logged session must show (`ended`, `stopped`, `demos`: taken before the cleanup;
    `more_maps`: peeks told another map is left, it may end "complete", once perfect)."""
    sd = serverdrills.DRILLS[drill]
    st = sd.selftest
    rs = serverdrills.rows(drill, a["server"]) if a.get("server") else []
    reps = [r for r in rs if "result" in r]
    tracker = json.loads((tmp / "tracker.json").read_text()) if (tmp / "tracker.json").exists() else {}
    logged = [s for s in tracker.get("sessions", []) if s.get("drill") == drill and s.get("date") == a["date"]
              and (s.get("evidence") or {}).get("log", {}).get("ended") is not None]
    credit = ledger._read(tmp / "ledger.json")
    g = sd.score(rs)
    end = "complete" if more_maps and g["ended"] == "complete" else st.end  # type: ignore[union-attr]
    return [
        ("the server came up and the plugin loaded the session", bool(a.get("server"))),
        ("reps ran and wrote result lines", bool(reps)),
        ("a hot reload mid-session kept his spot and counts", a.get("kept") is True),
        *(st.checks(rs if st.rows else reps, more_maps=True) if more_maps else st.checks(rs if st.rows else reps)),  # type: ignore[union-attr]
        (f"the plugin ended the session: {end}", g["ended"] == end),
        *skip_checks(rs),
        ("the coach logged the session (verified, scored)", bool(logged) and logged[-1]["value"] == g[metric(drill)]),
        ("the lock got signed minutes", bool(credit)),
        ("the session ended (no active session left)", ended),
        ("the coach stopped the server", stopped),
        ("GOTV recorded the session's demo", any(f.stat().st_size > DEMO_MIN_B for f in demos)),
        ("the demo can be read (demoparser2)", bool(demos) and all(recording.readable(f) for f in demos)),
        ("one round, its clock at 60 min: no round end, no freeze time back",
         bool(demos) and all(recording.one_round(f) for f in demos)),
    ]


def skip_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """The anti-rage skip, once in every self-test (coach.skipped.stage; flow: a cue, session "test_skip"): one skip
    row, the spot named; no rep of it after the skip; the session went on to other spots."""
    at = [i for i, r in enumerate(rows) if r.get("event") == "skip"]
    row = rows[at[0]] if at else {}
    after = [r for r in rows[at[0] + 1:] if "result" in r] if at else []
    return [("!skip ended the spot he was on: one skip row with its label and reason",
             len(at) == 1 and bool(row.get("label")) and row.get("reason") == "e2e self-skip"),
            ("the skipped spot wrote no rep after it", bool(at) and all(row.get("label") != r.get("label") for r in after)
             and not any("skipped" in r for r in rows if "result" in r)),
            ("the session went on after the skip: another spot's rep", bool(after))]


GUARD_UNIT = "cs2-guard.service"
DEMO_MIN_B = 1024   # a demo with frames, not just a header


def guard_said() -> str:
    """The CS2 guard's latest verdict today, no level word ('' if none)."""
    out = subprocess.run(["journalctl", "--user", "-u", GUARD_UNIT, "--since", "today", "--no-pager", "-o", "cat"],
                         check=False, capture_output=True, text=True).stdout
    said = [ln for ln in out.splitlines() if "locking" in ln]
    return re.sub(r"^(DEBUG|INFO|WARNING|ERROR)\s+", "", said[-1]) if said else ""


def lock_refusal(run_s: float, now: datetime | None = None) -> str | None:
    """No test while the CS2 lock is up or may come in the run."""
    said = guard_said()
    if said.startswith("locking:"):
        return f"the CS2 lock is up ({said}): not now"
    if (m := re.search(r"no lock until (\d{1,2}):(\d{2})", said)):
        now = now or datetime.now()
        at = now.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0)
        if (at - now).total_seconds() < run_s:
            return f"the CS2 lock may come at {m[1]}:{m[2]}, inside the run: not now"
    return None
