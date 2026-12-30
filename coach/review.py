"""Practice review: what every recorded session (coach.history) and every logged score
(tracker) says about the plan and about how kuhy plays.

Per drill: how sessions end (logged or not, and what kept them from verifying), the score
against the drill's target over time, for the official deathmatch whether he kept his rule
and his sessions compared per gun (coach.dmgun), and, for server drills, the reps themselves (how they
ended, moving shots, the weakest spot). From that, plan suggestions: shorten a block that
never verifies, move a drill at target to maintenance, change one that does not improve,
bring back one not practised. Then drill against match: a skill clean in the drill but not
in matches has not transferred.

Usage: python -m coach.review   -> reports/review-YYYY-MM-DD.md (+ prints path)
"""
from __future__ import annotations

import json
import statistics
from collections import Counter
from datetime import date, timedelta

from coach import (
    dmdrill,
    dmgun,
    dmwarmup,
    history,
    idlephase,
    matchvalve,
    peekburst,
    peekcounterreview,
    peekearly,
    peekfloor,
    peekreplay,
    peekwon,
    peektrigger,
    strafeflow,
    strafeflowtarget,
    strafetoward,
    tradedrill,
    tradefloor,
    tradereach,
    tradesight,
    xhairmoving,
    xhairscore,
)
from coach.paths import MATCHES, REPORTS

RECENT_DAYS = 7
STREAK = 3          # sessions at target in a row: maintenance
FLAT_AFTER = 6      # sessions with no gain over the first ones: change the drill
SHORT = {"ok_time": "active minutes", "ok_shots": "shots", "seen_map": "the drill map (never reached)",
         "ok_reps": "reps that got there (timings: arrivals)"}
FAIL = {"lost", "spray_miss", "pistol_spam", "no_followup", "held_auto", "won_slow_followup", "moved_burst", "won_moving_followup", "stayed_after_miss", "nade_unused", "no_util", "peeked_with_nade", "moving_again", "wrong_target", "won_moving", "won_exposed", "won_slow_trigger", "won_nocounter", "traded_moving", "traded_held", "lost_hit", "no_swing", "blind_fire", "moving",
        "timeout", "unfinished", "missed", "wrong_lineup", "bounced", "miss",
        "height", "parked", "slow", "angle", "noscope", "sprayed"}
MATCH_MOVING = ("moving_first_shots_pct", 15.0)  # coach.report's target


def _met(v: float, target: float, higher: bool) -> bool:
    return v >= target if higher else v <= target


def _gap(v: float, target: float, higher: bool) -> float:
    """How far from target, relative (0 at or past it)."""
    if not target:
        return 0.0
    return max(0.0, (target - v) / target if higher else (v - target) / target)


def reps(rows: list[dict]) -> dict:
    """The plugin's rep lines of one or more sessions: counts by result, moving and head
    shares, and the spot that fails most (2 reps at least)."""
    rs = [r for r in rows if "result" in r]
    out: dict = {"n": len(rs), "results": dict(Counter(str(r["result"]) for r in rs))}
    for key in ("moving", "head"):
        known = [r[key] for r in rs if isinstance(r.get(key), bool)]
        if known:
            out[f"{key}_pct"] = round(100 * sum(known) / len(known), 1)
    shots = [r["moving_shots"] > 0 for r in rs if isinstance(r.get("moving_shots"), int)]  # peeks: any shot after the first moving
    if shots:
        out["burst_moving_pct"] = round(100 * sum(shots) / len(shots), 1)
    stops = [r["stop"] for r in rs if r.get("stop")]  # the strafe drill since 2026-12-17
    if stops:
        out["counter_pct"] = round(100 * stops.count("counter") / len(stops), 1)
        out["release_pct"] = round(100 * (stops.count("release") + stops.count("late")) / len(stops), 1)
        out["late_pct"] = round(100 * stops.count("late") / len(stops), 1)  # tapped, clicked late: part of release (idea 1797772856-1)
    by: dict[str, list[bool]] = {}
    for r in rs:
        if r.get("label") and r["result"] not in peekreplay.AWAY:  # a rep he was away for is no fail
            by.setdefault(str(r["label"]), []).append(r["result"] in FAIL or str(r["result"]).startswith("timeout") or r.get("moving") is True)
    worst = [(sum(f) / len(f), len(f), k) for k, f in by.items() if len(f) >= 2 and any(f)]
    if worst:
        share, n, label = max(worst)
        out["worst"] = {"label": label, "failed": round(share * n), "of": n}
    return out


def _short(h: list[dict]) -> tuple[list[dict], str | None]:
    """Sessions that ended unverified, and what they most often lacked."""
    bad = [x for x in h if x.get("why") in ("dropped", "no_queue", "long_queue", *history.OFF_MAP, "stale", "partial") and not (x.get("evidence") or {}).get("verified")]
    lack = Counter(k for x in bad for k in SHORT if (x.get("evidence") or {}).get(k) is False)
    return bad, (SHORT[lack.most_common(1)[0][0]] if lack else None)


QUEUE = {"queued": "searching (he left)", "trying": "still clicking (queue never got through)",
         "timeout": "queue timed out", "aspect": "queue failed (not 16:9)", "error": "queue failed (error)",
         "none": "no queue ran"}  # coach.dmqueue.state, as coach.history keeps it


def queue_states(h: list[dict]) -> Counter[str]:
    """The coach's DM queue state as each start off the map ended: its retries and no_queue lines."""
    qs: Counter[str] = Counter()
    for x in h:
        qs.update({str(k): int(n) for k, n in (x.get("queue_retry_states") or {}).items()})
        if x.get("queue_state"):
            qs[str(x["queue_state"])] += 1
    return qs


def no_shows(h: list[dict]) -> int:
    """The latest sessions in a row that never reached the map (0 minutes on it)."""
    n = 0
    for x in reversed(h):
        if (x.get("evidence") or {}).get("on_map_min") != 0:
            break
        n += 1
    return n


def drill(d: dict, h: list[dict], values: list[float]) -> tuple[list[str], list[str]]:
    """Findings and plan suggestions for one drill (`h`: its history, `values`: its logged scores)."""
    facts, plan = [], []
    target, higher = d.get("target"), d.get("higher", True)
    why = Counter(x.get("why") for x in h)
    if h:
        facts.append(f"{len(h)} session(s) recorded: " + ", ".join(f"{n} {w}" for w, n in why.most_common()))
    if retries := sum(x.get("queue_retries") or 0 for x in h):  # DM starts dropped off the map (coach.history)
        secs = sum(x.get("queue_retry_s") or 0 for x in h)
        facts.append(f"{retries} queue retries before them ({secs} s), none recorded as a session")
    if qs := queue_states(h):  # review 1797520982: a failed queue, or did he quit?
        facts.append("DM starts left in the menu, by the coach's queue: " + ", ".join(f"{n} {QUEUE.get(k, k)}" for k, n in qs.most_common()))
    if (shows := no_shows(h)) >= 2:  # pick 1797510961-2: a pattern, not two stray drops
        facts.append(f"{shows} starts in a row never reached the map (last one included)")
        plan.append(f"{d['name']}: {shows} starts in a row with 0 minutes on the map. It needs a start that "
                    "lands on a map, not more tries" + (" (queue PLAY > Deathmatch)" if d.get("id") == "dm" else ""))
    bad, lack = _short(h)
    if len(bad) >= 2 and 2 * len(bad) >= len(h):
        act = [x["evidence"]["active_min"] for x in bad if (x.get("evidence") or {}).get("active_min") is not None]
        mean = f", {statistics.mean(act):.1f} active min on average" if act else ""
        facts.append(f"{len(bad)} ended before they verified{mean}; most often short of {lack or 'nothing known'}")
        if lack == "active minutes":
            plan.append(f"{d['name']}: sessions stop before {d.get('minutes')} min count. Shorten the block, or find what ends them")
        elif lack == "shots":
            unit = (bad[-1].get("evidence") or {}).get("shots_of", "shots")  # spray counts sprays (idea 1797521996-3)
            plan.append(f"{d['name']}: {d.get('min_shots')} {unit} is more than a session reaches. Lower min_shots or fire more per rep")
        elif lack:
            plan.append(f"{d['name']}: the map was never reached. A launch problem, not practice")
    if values and target is not None:
        last = values[-1]
        facts.append(f"score {last} (target {target}{'+' if higher else ' or less'}), {len(values)} logged"
                     + (f", first {values[0]}" if len(values) > 1 else ""))
        if len(values) >= STREAK and all(_met(v, target, higher) for v in values[-STREAK:]):
            plan.append(f"{d['name']}: at target {STREAK} sessions running. Maintenance (fewer minutes); the time goes to a weaker drill")
        elif len(values) >= FLAT_AFTER:
            first, now = statistics.mean(values[:STREAK]), statistics.mean(values[-STREAK:])
            if (now <= first) if higher else (now >= first):
                plan.append(f"{d['name']}: no gain in {len(values)} sessions ({first:.1f} then, {now:.1f} now). Change the drill or how it is done")
    judged = [x for x in h if isinstance((x.get("evidence") or {}).get("rules"), dict)][-5:]
    if judged:  # official deathmatch: did he keep the rule, session by session
        rs = [x["evidence"]["rules"] for x in judged]
        facts.append(f"rules kept in {sum(r.get('kept') is True for r in rs)} of the last {len(rs)} sessions")
        facts += [f"{_day(x)}: {dmdrill.report(x['evidence']['rules'])}" for x in judged]
        facts += dmgun.per_gun(h)  # every scored session, compared on the same rifle
        facts += dmwarmup.compare(h)  # with the flow just before it and without (review 1797522104)
        broke = Counter(c["what"] for r in rs for c in r.get("checks") or [] if c.get("ok") is False and not c.get("info"))
        if broke:
            what, n = broke.most_common(1)[0]
            plan.append(f"{d['name']}: the rule you break most is {what} ({n} of {len(rs)} sessions). Slow down for it")
    if d.get("id") == "trade":  # its spots under the gate's per-spot floor, session by session (coach.tradefloor)
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := tradefloor.line(tradedrill.score(x.get("rows") or [])))]
        facts += tradereach.lines(h[-5:])  # the spots left out, out of reach (review 1797710241340)
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := tradesight.line(tradedrill.score(x.get("rows") or [])))]  # review 1797757861
    if d.get("id") == "peeks":  # both numbers beside the gate's: head first, and head-first wins (review 1797710335)
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := peekwon.line(peekburst.score(x.get("rows") or [])))]
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := peekfloor.line(peekburst.score(x.get("rows") or [])))]  # idea 1797710335-1
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := peektrigger.line(peektrigger.medians(x.get("rows") or [])))]
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := peekearly.line(x.get("rows") or []))]  # idea 1797710777-3
    if d.get("id") == "flow":  # each run side apart (review 1797611987), the gap target (review 1797772732)
        facts += [f"{_day(x)}: {ln}" for x in h[-5:] if (ln := strafeflowtarget.line(strafeflow.score(x.get("rows") or [])))]
    facts += xhairmoving.facts(h, xhairscore.score)  # xhair: spots moving on his head (idea 1797771641-1)
    facts += idlephase.facts(h)  # peeks: the idle shots by phase (idea 1797684198-4)
    facts += strafetoward.facts(h) + peekcounterreview.facts(h)  # peeks: head first, moving and counter-strafes, the last info (idea 1797684756-4)
    r = reps([row for x in h[-5:] for row in x.get("rows") or []])
    if r["n"]:
        line = f"last {r['n']} reps: " + ", ".join(f"{n} {k}" for k, n in sorted(r["results"].items(), key=lambda x: -x[1]))
        line += "".join(f"; {k.removesuffix('_pct')} {r[k]}%" for k in ("moving_pct", "burst_moving_pct", "counter_pct", "release_pct", "late_pct", "head_pct") if k in r)
        facts.append(line)
        if "worst" in r:
            w = r["worst"]
            facts.append(f"weakest spot: {w['label']} ({w['failed']}/{w['of']} failed)")
    return facts, plan


def _day(x: dict) -> str:
    return str(x.get("date") or "")


def build(plan: dict, tracker: dict, hist: list[dict], matches: list[dict], today: date | None = None) -> str:
    today = today or date.today()
    since = (today - timedelta(days=RECENT_DAYS)).isoformat()
    sessions = tracker.get("sessions", [])
    out = [f"# Practice review: {today}", "",
           f"{len(hist)} session(s) recorded, {len(sessions)} logged with a score.", ""]
    advice, gaps, idle = [], [], []
    drill_moving = None
    for d in plan.get("drills", []):
        h = [x for x in hist if x.get("drill") == d["id"]]
        values = [float(s["value"]) for s in sessions if s.get("drill") == d["id"] and s.get("value") is not None]
        if not h and not values:
            idle.append(d["name"])
            continue
        facts, todo = drill(d, h, values)
        out += [f"## {d['name']}", "", *[f"- {f}" for f in facts], ""]
        advice += todo
        if values and d.get("target") is not None:
            gaps.append((_gap(values[-1], d["target"], d.get("higher", True)), d["name"]))
        if not any(_day(x) >= since for x in [*h, *(s for s in sessions if s.get("drill") == d["id"])]):
            idle.append(d["name"])
        if d["id"] == "strafe":
            drill_moving = reps([row for x in h[-5:] for row in x.get("rows") or []]).get("moving_pct")
    key, limit = MATCH_MOVING
    match_moving = [m[key] for m in matches[-10:] if isinstance(m.get(key), (int, float))]
    out += [*matchvalve.section(hist), "## How you play: drill against match", ""]
    if drill_moving is not None and match_moving:
        mm = round(statistics.mean(match_moving), 1)
        out.append(f"- Moving first shots: {drill_moving}% in the strafe drill, {mm}% in your last {len(match_moving)} matches")
        if mm > limit and mm > drill_moving + 10:
            advice.append("Counter-strafe holds in the drill but not in matches: practise it under pressure (deathmatch, A-D only)")
    else:
        out.append("- Not enough yet: needs strafe drill reps and analysed matches")
    out.append("")
    if gaps and max(gaps)[0] > 0:
        advice.append(f"Furthest from target: {max(gaps)[1]}. Give it the spare minutes")
    if idle:
        advice.append(f"Not practised in {RECENT_DAYS} days: {', '.join(dict.fromkeys(idle))}")
    out += ["## Suggestions for the plan", "", *([f"- {a}" for a in advice] or ["- None: keep the plan"]), ""]
    return "\n".join(out)


def main() -> None:
    from coach.gui_data import load_tracker
    from coach.gui_data import plan as load_plan
    matches = [json.loads(p.read_text()) for p in sorted(MATCHES.glob("*.json"), key=lambda p: p.stat().st_mtime)] \
        if MATCHES.exists() else []
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"review-{date.today()}.md"
    path.write_text(build(load_plan(), load_tracker(), history.load(), matches))
    print(path)


if __name__ == "__main__":
    main()
