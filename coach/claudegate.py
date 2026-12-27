"""The coach's Claude calls pause near his weekly usage limit (kuhy, 2026-12-20, at 95 % of it: "make sure you will
NOT run until we reset our usage weekly limit, also PAUSE reviews, claude analysis ... when we hit a usage limit
threshold").

paused() says why they are paused, or None: either his pause (data/claude_pause.json, {"until": ts, "why": str},
`python -m coach.claudegate pause [until_ts]`, by default until the week resets), or the board's usage reading
(~/.cache/todoImplementer/usage-probe.json, its seven_day utilization at THRESHOLD or over, read in the last STALE_S,
until its resets_at). While paused, no session, round or week review asks Claude (they stay pending, marked
"paused"), the in-game chat answers its fallback line, and coach.ideas nudges no board task.
resume() (`python -m coach.claudegate resume`, run by cs2-coach-ideas.service each time) starts the reviews the
pause held back once it is over; nothing while paused.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from coach.paths import ROOT

PAUSE = ROOT / "data" / "claude_pause.json"
PROBE = Path.home() / ".cache" / "todoImplementer" / "usage-probe.json"
THRESHOLD = 0.90    # of the weekly limit: he stopped all work at 0.95
STALE_S = 3 * 3600  # an older reading says nothing: the gate follows his own pause only
WEEK_S = 7 * 86400


def _json(f: Path) -> dict:
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _num(v: object) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def week(probe: dict | None = None) -> dict:
    """The probe's seven-day reading: {"use": 0..1 or None, "resets": ts or None, "at": ts or None}."""
    p = _json(PROBE) if probe is None else probe
    s = p.get("seven_day") if isinstance(p.get("seven_day"), dict) else {}
    return {"use": _num(s.get("utilization")), "resets": _num(s.get("resets_at")), "at": _num(p.get("at"))}


def paused(now: float | None = None) -> str | None:
    """Why the coach may not ask Claude now, or None."""
    now = time.time() if now is None else now
    mine = _json(PAUSE)
    until = _num(mine.get("until"))
    if until is not None and until > now:
        return f"paused by kuhy until {time.strftime('%a %d %b %H:%M', time.localtime(until))}: {mine.get('why') or 'usage'}"
    w = week()
    if (w["use"] is not None and w["use"] >= THRESHOLD and w["at"] is not None and now - w["at"] <= STALE_S
            and (w["resets"] is None or w["resets"] > now)):
        at = f" until {time.strftime('%a %d %b %H:%M', time.localtime(w['resets']))}" if w["resets"] else ""
        return f"weekly usage at {w['use']:.0%} (pause from {THRESHOLD:.0%}){at}"
    return None


def pause(until: float | None = None, why: str = "weekly usage limit", now: float | None = None) -> float:
    """His pause, until `until` (default: the week's reset, else a week from now); the time it ends."""
    now = time.time() if now is None else now
    r = week()["resets"]
    end = until if until is not None else (r if r is not None and r > now else now + WEEK_S)
    PAUSE.parent.mkdir(parents=True, exist_ok=True)
    PAUSE.write_text(json.dumps({"until": end, "why": why, "made": now}, indent=1))
    return end


def held() -> tuple[list[str], list[str]]:
    """(session review ids, round review ids) the pause held back."""
    from coach import roundreview, sessionreview as S
    sess = []
    for f in sorted(S.REVIEWS.glob("*.json")) if S.REVIEWS.is_dir() else []:
        d = _json(f)
        if d.get("status") == "pending" and d.get("paused"):
            sess.append(str(d.get("id") or f.stem))
    rounds = [str(r.get("id")) for r in roundreview._tracker().get("reviews") or []
              if (r.get("feedback") or {}).get("status") == "pending" and (r.get("feedback") or {}).get("paused")
              or (r.get("feedback") or {}).get("ideas_due")]
    return sess, rounds


def _unit(name: str, mod: str, arg: str) -> bool:
    cmd = ["systemd-run", "--user", f"--unit={name}", "--collect", "--quiet", f"--working-directory={ROOT}",
           "--property=Nice=19", "uv", "run", "--frozen", "python", "-m", mod, arg]
    return subprocess.run(cmd, capture_output=True, check=False).returncode == 0


def resume(now: float | None = None) -> str:
    """Once the pause is over: start every review it held back. What it did."""
    why = paused(now)
    if why:
        return f"still {why}"
    sess, rounds = held()
    ok = [i for i in sess if _unit(f"cs2-coach-review-{i}", "coach.sessionreview", i)]
    ok += [i for i in rounds if _unit(f"cs2-coach-roundreview-{i}", "coach.roundreview", i)]
    return f"resumed {len(ok)} of {len(sess) + len(rounds)} held reviews" if sess or rounds else "nothing held"


def main(argv: list[str] | None = None) -> int:
    """`pause [until_ts]`, `resume`, or no argument: why it is paused."""
    args = argv if argv is not None else sys.argv[1:]
    if args[:1] == ["pause"]:
        end = pause(float(args[1]) if args[1:] else None)
        print(f"paused until {time.strftime('%a %d %b %H:%M', time.localtime(end))}")
    elif args[:1] == ["resume"]:
        print(resume())
    elif args[:1] == ["unpause"]:
        PAUSE.unlink(missing_ok=True)
        print(paused() or "not paused")
    else:
        print(paused() or "not paused")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
