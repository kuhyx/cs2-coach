"""Weekly report: last 10 matches vs the 10 before, top 3 weaknesses, rounds to watch.

Usage: python -m coach.report      -> reports/weekly-YYYY-MM-DD.md (+ prints path)
"""
from __future__ import annotations

import json
import statistics
from datetime import date

from coach.matchflags import KINDS
from coach.paths import MATCHES, REPORTS

INPUT_REPORTS = REPORTS / "inputs"
# metric: (target, higher_is_better, label)
TARGETS = {
    "moving_first_shots_pct": (15.0, False, "First shots fired while moving (counter-strafe)"),
    "deaths_traded_pct": (45.0, True, "Your deaths that got traded"),
    "untraded_deaths_with_team": (2.0, False, "Untraded deaths next to the team (per match)"),
    "opening_win_pct": (50.0, True, "Opening duels won"),
    "adr": (80.0, True, "ADR"),
    "hs_pct": (40.0, True, "Headshot %"),
    "util_dmg_per_round": (6.0, True, "Utility damage / round"),
    "enemies_flashed_per_round": (0.35, True, "Enemies flashed / round"),
}
INPUT_TARGETS = {
    "moving_pct": (10.0, False, "Practice: first shots with a move key held"),
    "counter_of_moving_stops_pct": (60.0, True, "Practice: stops done with a counter-strafe"),
}


def _avg(rows: list[dict], key: str) -> float | None:
    vals = [r[key] for r in rows if r.get(key) is not None]
    return round(statistics.mean(vals), 1) if vals else None


def _gap(val: float, target: float, higher: bool) -> float:
    return (target - val) / target if higher else (val - target) / target


def build() -> str:
    matches = [json.loads(p.read_text()) for p in sorted(MATCHES.glob("*.json"), key=lambda p: p.stat().st_mtime)]
    logs = [json.loads(p.read_text()) for p in sorted(INPUT_REPORTS.glob("*.json"))] if INPUT_REPORTS.exists() else []
    recent, prev = matches[-10:], matches[-20:-10]
    out = [f"# cs2-coach weekly report — {date.today()}", "",
           f"Matches analyzed: {len(matches)} (window: last {len(recent)}); practice input logs: {len(logs)}", ""]
    rows, gaps = [], []
    for key, (target, higher, label) in TARGETS.items():
        now, before = _avg(recent, key), _avg(prev, key)
        if now is None:
            continue
        trend = "" if before is None else ("▲" if now > before else "▼" if now < before else "=")
        rows.append(f"| {label} | {now} | {before if before is not None else '–'} {trend} | {target} |")
        gaps.append((_gap(now, target, higher), label, now, target))
    for key, (target, higher, label) in INPUT_TARGETS.items():
        now = _avg(logs[-5:], key)
        if now is not None:
            rows.append(f"| {label} | {now} | – | {target} |")
            gaps.append((_gap(now, target, higher), label, now, target))
    out += ["| Metric | Now | Before | Target |", "|---|---|---|---|", *rows, ""]
    out += ["## Top 3 weaknesses (biggest relative gap to target)", ""]
    for g, label, now, target in sorted(gaps, reverse=True)[:3]:
        if g > 0:
            out.append(f"- **{label}**: {now} vs target {target}")
    out += ["", "## Rounds to watch (open the demo, paste the command in console)", ""]
    for m in recent[-3:]:
        if lk := m.get("leak"):  # coach.matchflags: the kind of death that repeats
            out.append(f"- {m['demo']} ({m['map']}): your leak is **{lk['label']}**, {lk['count']} of {lk['of']}: {lk['cue']}"
                       + (f" Practice: {lk['practice']}" if lk.get("practice") else ""))
        for f in m.get("flagged_rounds", []):
            k = f.get("kind")
            cat = f"{KINDS[k][0]}: " if KINDS.get(k, ("",))[0] == "economy" else ""  # coach.economy's: no place
            kind = f" [{cat}{k}{', the leak' if f.get('leak') else ''}]" if k else ""
            at = f" @ {f['place']}" if f.get("place") or not cat else ""
            out.append(f"- {m['demo']} ({m['map']}) round {f['round']}{at}{kind}: {f['why']} — `{f['cmd']}`")
    deaths: dict[str, int] = {}
    for m in recent:
        for place, n in m.get("death_places", {}).items():
            deaths[f"{m['map']}:{place}"] = deaths.get(f"{m['map']}:{place}", 0) + n
    if deaths:
        out += ["", "## Where you die most", ""]
        out += [f"- {k}: {v}" for k, v in sorted(deaths.items(), key=lambda x: -x[1])[:5]]
    return "\n".join(out) + "\n"


def main() -> None:
    REPORTS.mkdir(exist_ok=True)
    path = REPORTS / f"weekly-{date.today()}.md"
    path.write_text(build())
    print(path)


if __name__ == "__main__":
    main()
