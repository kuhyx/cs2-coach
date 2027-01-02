"""The week's plan across his round reviews, written on its own (plan reports/review-plan-2026-12-19.md, idea
1797713043657-9: that plan was asked for by hand, kuhy 2026-12-19: "make sure some agent is looking at them ... and
plannign for imkprovments"; the next one should not need asking).

`python -m coach.reviewplan` (cs2-coach-ideas.service runs it every 30 min) checks due(): once every flagged round of
the weeks his new round reviews are of has a done review (coach.roundreview: Claude read it), and no plan was made
this week (Mon..Sun, coach.weekhours.week_start), it starts `python -m coach.reviewplan run` as a user unit of its own
(queue(), like roundreview.queue), so nothing waits for it. The run gives one headless, read-only Claude
(coach.sessionreview.ask) every new review with its flag, guide facts, his answers and Claude's read of it, plus the
matches' stats and the week's review time, and asks for the faults he makes again and again (counts, round refs),
what he reads right and wrong, what to watch, drill and review-mechanism items (each building on the open ideas) and
notes on open ideas. It writes reports/review-plan-<date>.md and its items file <same>.ideas.json ({"source",
"drill_changes"}, the hand plan's format), then coach.plan.add queues the items and coach.ideas.ensure() tells the
one task. Its state: data/reviewplan.json {status: running | failed | done, tried, read: the newest review id read,
made, report, plan, ideas, board}. Before the first run the hand plans (data/plans/, source reports/review-plan-*)
count as the last one: the reviews up to their id are read.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import date

from coach import changes, claudegate, hudrule, ideas, onechange, plan, roundreview as R, throwrule
from coach.paths import DEMOS, REPORTS, ROOT

RUN_S = 2700  # a run older than this is dead: two claude runs of reviewask.CLAUDE_S (1200) at most, the second its resume
RETRY_S = 6 * 3600  # a failed read is tried again after this
STATS = ("kd", "adr", "hs_pct", "moving_first_shots_pct", "deaths_traded_pct", "opening_win_pct",
         "util_dmg_per_round")
SHAPE = '{"report": str, "drill_changes": [{"drill": str, "title": str, "why": str, "change": str}]}'
EXAMPLE = "reports/review-plan-2026-12-19.md"


def _path():
    from coach import gui_data  # it imports coach.roundreview
    return gui_data.DATA.parent / "reviewplan.json"


def state() -> dict:
    try:
        s = json.loads(_path().read_text())
    except (OSError, ValueError):
        return {}
    return s if isinstance(s, dict) else {}


def _save(s: dict) -> None:
    f = _path()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.with_suffix(".tmp").write_text(json.dumps(s, indent=1))
    f.with_suffix(".tmp").replace(f)


def _monday(ts: float) -> date:
    from coach import weekhours
    return weekhours.week_start({}, date.fromtimestamp(ts))


def last(s: dict) -> tuple[int, float | None]:
    """(the newest review id the last plan read, when it was made). No run yet: the hand plans' newest id."""
    if s.get("made"):
        return int(s.get("read") or 0), float(s["made"])
    ids = [int(p["id"]) for p in plan.load() if str(p.get("source") or "").startswith("reports/review-plan-")
           and str(p.get("id", "")).isdigit()]
    return (max(ids), max(ids) / 1000) if ids else (0, None)


def matches() -> dict[str, dict]:
    """His analyzed matches by id, each with "_played": the demo's mtime, else the report's."""
    out = {}
    for f in sorted(R.MATCHES.glob("*.json")) if R.MATCHES.is_dir() else []:
        try:
            m = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        dem = DEMOS / f"{f.stem}.dem"
        if isinstance(m, dict):
            out[f.stem] = m | {"_played": (dem if dem.exists() else f).stat().st_mtime}
    return out


def _done() -> list[dict]:
    """His round reviews Claude has read, oldest first."""
    return [r for r in R._tracker().get("reviews") or [] if str(r.get("id", "")).isdigit()
            and (r.get("feedback") or {}).get("status") == "done"]


def week_of(r: dict, ms: dict[str, dict]) -> date | None:
    """The Monday of the week review `r`'s match was played in (else of the review's date)."""
    m = ms.get(str(r.get("match")))
    if m:
        return _monday(m["_played"])
    try:
        return _monday(time.mktime(date.fromisoformat(str(r.get("date"))).timetuple()))
    except ValueError:
        return None


def unreviewed(done: list[dict], ms: dict[str, dict], weeks: set) -> list[str]:
    """The flagged rounds ("<match> r<round>") of the matches played in `weeks` that have no done review."""
    out = []
    for i, m in ms.items():
        if _monday(m["_played"]) not in weeks:
            continue
        mine = [r for r in done if str(r.get("match")) == i]
        for f in m.get("flagged_rounds") or []:
            if not any(r.get("tick") == f.get("tick") or (r.get("round") and r.get("round") == f.get("round"))
                       for r in mine):
                out.append(f"{i} r{f.get('round')}")
    return out


def due(now: float) -> tuple[list[dict], str]:
    """(the new done reviews a plan is due on, "") or ([], why not)."""
    s = state()
    if s.get("status") == "running" and now - float(s.get("tried") or 0) < RUN_S:
        return [], "a plan is being written"
    if s.get("status") == "failed" and now - float(s.get("tried") or 0) < RETRY_S:
        return [], "the last read failed; tried again later"
    read, made = last(s)
    if made is not None and _monday(made) == _monday(now):
        return [], "a plan was made this week"
    done = _done()
    new = [r for r in done if int(r["id"]) > read]
    if not new:
        return [], "no new round review"
    ms = matches()
    left = unreviewed(done, ms, {w for r in new if (w := week_of(r, ms))})
    if left:
        return [], f"{len(left)} flagged rounds not reviewed yet: " + ", ".join(left[:5])
    return new, ""


def _match(m: dict) -> dict:
    return {"map": m.get("map"), "played": date.fromtimestamp(m["_played"]).isoformat(),
            "leak": {k: (m.get("leak") or {}).get(k) for k in ("kind", "count", "of")},
            "stats": {k: m.get(k) for k in STATS},
            "flags": [{k: f.get(k) for k in ("round", "kind", "place", "why")} for f in m.get("flagged_rounds") or []]}


def brief(new: list[dict], ms: dict[str, dict]) -> dict:
    """Everything the read gets: the week's review time, the matches and each new review with Claude's read."""
    from coach import gui_data, weekhours
    try:
        review_h = weekhours.week(gui_data.plan(), date.today()).get("review_h")
    except (OSError, ValueError, KeyError):
        review_h = None
    used = {str(r.get("match")) for r in new}
    return {
        "week": {"review_h": review_h, "reviews": len(new), "review_s": sum(int(r.get("seconds") or 0) for r in new)},
        "matches": {i: _match(m) for i, m in ms.items() if i in used},
        "reviews": [{"id": r["id"]} | {k: v for k, v in R.brief(r, []).items() if k != "earlier"}
                    | {"coach": {k: R.coach_read(r).get(k) for k in ("read", "plan", "corrections", "lessons")},
                       "drill_changes": [c.get("id") for c in (r.get("feedback") or {}).get("drill_changes") or []]}
                    for r in new],
        "earlier_plans": sorted(f"reports/{f.name}" for f in REPORTS.glob("review-plan-*.md")),
    }


def prompt(b: dict) -> str:
    return ("You are kuhy's CS2 coach. He reviewed every round the coach flagged in his matches this week: he "
            "watched each replay, answered the guide's questions (answers: his pick next to the demo's, and the "
            "verdict) and wrote what he will do instead (note); coach is Claude's read of each review. Read across "
            f"them all, as in {EXAMPLE} (read it, and the earlier plans, for the format and what was planned "
            "before), and write this week's plan: report, markdown: 1. the faults he makes again and again, each "
            "with its count and round refs (match short name + round), and the numbers behind them; 2. what he "
            "reads right and what he reads wrong (his picks and notes against the demo); 3. 2 to 4 things to "
            "watch in his next games; 4. the drill and review items below, one line each; 5. notes on the open "
            "ideas (EARLIER IDEAS) these reviews bear on. drill_changes: at most ONE in all, only where no "
            "done, accepted or open idea already trains it (then name that id in the report instead); each why "
            f"starts with 'Plan <the report's path>' and cites counts; drill \"review\" for a change to the review "
            "itself (the app's review page, the flags, the guide, the reads). You may read drills/, plugins/ and "
            "coach/. " + throwrule.THROWS + " " + onechange.RULE + " " + hudrule.SENTENCE + f" Answer with ONE JSON object only, no prose around it, shaped: {SHAPE}\n\nTHE WEEK:\n"
            + json.dumps(b, default=str))


def _free(day: str) -> str:
    """The plan's file name: review-plan-<day>, else -2, -3, ... (a plan of that day exists)."""
    n, name = 1, f"review-plan-{day}"
    while (REPORTS / f"{name}.md").exists():
        n += 1
        name = f"review-plan-{day}-{n}"
    return name


def run(now: float) -> dict | None:
    """Write the week's plan and queue its items; None when none is due."""
    from coach import sessionreview as S
    new, why = due(now)
    if not new or claudegate.paused(now):
        print(why if not new else claudegate.paused(now))
        return None
    s = state()
    _save(s | {"status": "running", "tried": now})
    prior = ideas.earlier(S.load(), S._done())
    a = S.ask(prompt(brief(new, matches())) + ideas.context(prior) + changes.rejected())
    report = str((a or {}).get("report") or "").strip()
    if not report:
        _save(s | {"status": "failed", "tried": now, "error": S.WHY["error"] or "no report in the answer"})
        S.failed(_monday(now).isoformat(), "Week plan",  # one id a week: its retries are one idea
                 S.WHY["error"] or "no report in the answer")
        return {"status": "failed"}
    name = _free(date.fromtimestamp(now).isoformat())
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{name}.md").write_text(report + "\n")
    raw = {"source": f"reports/{name}.md",
           "drill_changes": onechange.one([c for c in (a or {}).get("drill_changes") or [] if isinstance(c, dict)])}
    items = REPORTS / f"{name}.ideas.json"
    items.write_text(json.dumps(raw, indent=1))
    got = plan.add(items) if plan.items(raw) else {"id": None, "drill_changes": []}
    out = {"status": "done", "tried": now, "made": now, "read": max(int(r["id"]) for r in new),
           "report": raw["source"], "plan": got["id"] if got["drill_changes"] else None,
           "ideas": [c["id"] for c in got["drill_changes"]], "board": ideas.ensure()}
    _save(out)
    return out


def queue() -> bool:
    """Start the run in a user unit of its own: never waits for it. False if it did not start (one runs)."""
    cmd = ["systemd-run", "--user", "--unit=cs2-coach-reviewplan", "--collect", "--quiet",
           f"--working-directory={ROOT}", "--property=Nice=19", "uv", "run", "--frozen",
           "python", "-m", "coach.reviewplan", "run"]
    return subprocess.run(cmd, capture_output=True, check=False).returncode == 0


def kick(now: float) -> str:
    new, why = due(now)
    if not new:
        return f"no plan: {why}"
    if claudegate.paused(now):
        return f"no plan: {claudegate.paused(now)}"
    return f"plan started on {len(new)} reviews" if queue() else "plan not started: one runs already"


def main(argv: list[str] | None = None) -> int:
    """`run`: write the plan now if due; no argument: start it in the background if due."""
    args = argv if argv is not None else sys.argv[1:]
    if args[:1] == ["run"]:
        out = run(time.time())
        return 1 if out and out["status"] == "failed" else 0
    print(kick(time.time()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
