"""Rule deathmatch: Valve's official Deathmatch against real people, with the coach judging
whether he keeps the rule his matches call for (kuhy: "deathmatch mode is silly, it should be
against real people on real servers, just make the observer report if I am actually adhering
to rules; and only 2 bots? hardly a deathmatch").

The coach does not load a map: it starts CS2 and queues Deathmatch in its menu (coach.dmqueue;
he queues by hand only if that fails).
The session counts while GSI reports mode "deathmatch". Nothing runs on the server side, so
the rules are judged from what the coach sees on his side:

  GSI          his kills and headshot kills, and the gun in his hands at each kill
               (player_weapons: the active weapon)
  input log    his first shots (coach.inputs: moving, or stopped first) and how long he
               held mouse1 (coach.dmbursts: a hold past SPRAY_MS fires a 6th rifle bullet, past
               the burst; his presses, bursts and bullets each counted under its own name)
  csgo/logs/   a server log CS2 starts for each game it hosts itself (cs2ctl's
               listenserver.cfg: log on): one in the session is an offline game with bots,
               not Valve's DM (GSI reports both as mode deathmatch): no score then

His guns: the ones he kills with and opens fire with in his matches (coach.analyze's
kill_weapons and first_shot_weapons, or lost duels' guns), at
most MAX_GUNS, no snipers, shotguns or zeus. Of his
rifles one counts a side, AK with the Glock, M4A1-S with the USP (coach.dmside, rules["sides"]).

The rule (coach.dmrule): whichever of his two shooting habits is further off its target in
coach.report.TARGETS, from his matches, and past the tap stage from his DM sessions too.
Moving first shots far above 15 %: "tap" (stop, then tap or burst, never more than
BURST_MAX bullets). Headshots far under 40 %: "hs" (only headshot kills
count, no spray past BURST_MAX). Either way: his own guns.

judge() gives the session's score, kills_10min (kills with his guns, headshot kills only
under "hs", under "tap" only kills whose fight he opened still or counter-strafed (coach.dmopen;
the rest in rules["lost"] by opening), per 10 live minutes in DM), and "rules": each check with
its value, its limit and whether he kept it. coach.history keeps it per session, coach.review reports it.
Under "tap" also his counter-strafed share of the stops from movement, a hard check that, broken,
holds the score under the gate (coach.dmcounter; review 1797520982). A first shot is moving over
34 % of his gun's top speed, as the strip replays his keys (coach.dmshots): a release still slides
(review 1797522104). The report line has his median stop to shot, all, counter and release,
and his moving first shots on W/S and on A/D apart (review 1797522606).
Each DM map is also judged on its own, rules["maps"], and the weekly block's maps (coach.dmmaps);
under "tap" each map has a moving target that steps down (coach.dmstep). Kills per opening: coach.dmrate.
Under "tap" his HS vs his baseline: coach.dmhs.

    python -m coach.dmdrill  # write data/dm/dm.json

The live hint and warning (the lock's strip) are in coach.dmhint.
"""
from __future__ import annotations

import json
import re
import time
from collections import Counter
from pathlib import Path

from coach import dmbursts, dmcounter, dmdead, dmfollow, dmhs, dmmaps, dmnokill, dmoffgun, dmopen, dmrate, dmshots, dmside, dmspots, dmstep, history, paths, setups
from coach.dmhint import hint, recent  # noqa: F401  (hint: practice.live)
from coach.dmlast import last_shots
from coach.dmopen import gun_kills  # noqa: F401  (tests, test_dm_retries)
from coach.dmrule import HARD_AFTER, MOVING_CHECK, counter_hard, moving, pick, rule  # noqa: F401
from coach.paths import ROOT
from coach.peekreplay import classname
from coach.report import TARGETS
from coach.session_math import on_live

OUT = ROOT / "data" / "dm"
FILE = "dm.json"
MAX_GUNS = 3
BURST_MAX = 5
SECS = 600
MIN_SECS = 60  # fewer seconds in DM: no kills_10min
FALLBACK = "weapon_ak47"
NOT_DM = {"awp", "ssg08", "g3sg1", "scar20", "nova", "xm1014", "mag7", "sawedoff", "taser"}
MOVING_MAX = TARGETS["moving_first_shots_pct"][0]   # % first shots on the move
HS_MIN = TARGETS["hs_pct"][0]                        # % headshot kills
SPRAY_MAX = 10.0              # % of his bursts that may run long
GUNS_MIN = 80.0               # % of his kills with his guns
LOCAL_LEAD_S = 60             # a local game's log starts at its map load, before GSI says DM
STAMP = re.compile(r"^(\d{4}_\d{2}_\d{2}_\d{6})(?:_\d+)?\.log$")


def guns(matches: list[dict]) -> list[str]:
    """His most used DM guns (weapon_ classnames), most used first."""
    def ok(w: object) -> str | None:
        cn = classname(str(w))
        return cn if cn and cn.removeprefix("weapon_") not in NOT_DM else None
    c: Counter[str] = Counter()
    for m in matches:
        for key in ("kill_weapons", "first_shot_weapons"):
            for w, n in (m.get(key) or {}).items():
                if cn := ok(w):
                    c[cn] += int(n)
    if not c:
        for m in matches:
            for d in m.get("lost_duels") or []:
                if cn := ok(((d.get("trace") or {}).get("me") or {}).get("weapon")):
                    c[cn] += 1
    return [w for w, _ in c.most_common(MAX_GUNS)] or [FALLBACK]


def setup(matches: list[dict], past: list[dict] | None = None) -> dict:
    """His guns, and the rule from his matches and, past the tap stage, his DM sessions
    (coach.dmrule.pick; `past`: his history by default)."""
    r, why = pick(matches, history.load() if past is None else past)
    return {"guns": guns(matches), "rule": r, "why": why}


def dm_file(folder: Path = OUT) -> Path:
    return folder / FILE


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/dm/dm.json from all his matches and his DM history (no matches: nothing written)."""
    out.mkdir(parents=True, exist_ok=True)
    ms = setups.load_matches() if matches is None else matches
    if not ms:
        return []
    dm_file(out).write_text(json.dumps(setup(ms), separators=(",", ":")))
    return [dm_file(out)]


def load(folder: Path | None = None) -> dict:
    """His guns and rule (dm.json); before ingest wrote it, the default: the AK, tap."""
    try:
        return json.loads(dm_file(folder or OUT).read_text())
    except (OSError, json.JSONDecodeError):
        return setup([], [])


# ---- judging a session from GSI and the input log

def _logs_dir() -> Path | None:
    """His CS2's csgo/logs (tests fence it: conftest)."""
    cs2 = paths.cs2_dir()
    return cs2 / "game" / "csgo" / "logs" if cs2 else None


def local_games(wins: list[tuple[float, float]], logs_dir: Path | None = None) -> int:
    """Local (offline, bots) games he played in the session: the server logs CS2 started in
    its windows. cs2ctl's listenserver.cfg turns the log on for every game CS2 hosts itself;
    on Valve's servers it never runs, so an official deathmatch leaves none."""
    logs_dir = logs_dir or _logs_dir()
    if logs_dir is None or not logs_dir.is_dir():
        return 0
    starts = set()
    for f in logs_dir.glob("*.log"):
        if (m := STAMP.match(f.name)) and _hosted_map(f):
            starts.add(time.mktime(time.strptime(m.group(1), "%Y_%m_%d_%H%M%S")))
    return sum(any(lo - LOCAL_LEAD_S <= t <= hi for lo, hi in wins) for t in starts)


def _hosted_map(log: Path) -> bool:
    """The log hosted a real map. CS2 starts its own '<empty>' map behind the main menu at
    every launch (12-17: his 34-kill DM lost its score to that), which is no offline game."""
    try:
        text = log.read_text(errors="replace")
    except OSError:
        return False
    return bool(m := re.search(r'Started:\s+"([^"]*)"', text)) and m.group(1) not in ("", "<empty>")


def _pct(part: float, whole: float) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _check(what: str, value: float | None, limit: float, higher: bool) -> dict:
    ok = None if value is None else (value >= limit if higher else value <= limit)
    return {"what": what, "value": value, "limit": limit, "higher": higher, "ok": ok}


def _checks(rule: str, mine: set[str], by: dict, first: dict, bc: dict) -> tuple[list[dict], int, int]:
    """The rule's checks (but offline games), the kills and the counted ones: of a session or a map."""
    kills = sum(k for k, *_ in by.values())
    own = [by[g] for g in by if g in mine]  # under "tap" a kill counts only opened still or counter (dmopen)
    n_counted = sum(h for _, h, _ in own) if rule == "hs" else dmopen.counted(own)
    checks = [_check("your guns (% of kills)", _pct(sum(k for k, *_ in own), kills), GUNS_MIN, True),
              _check("bursts past 5 bullets (%)", _pct(bc["long_bursts"], bc["bursts"]), SPRAY_MAX, False) | dmbursts.check(bc)]
    if rule == "tap":
        checks.append(moving(_check(MOVING_CHECK, first.get("moving_pct"), MOVING_MAX, False), first.get("first_shots", 0)))
        checks.append(dmcounter.check(first.get("counter_of_moving_stops_pct")))
    else:
        checks.append(_check("headshot kills (%)", _pct(sum(c[1] for c in by.values()), kills), HS_MIN, True))
    return checks, kills, n_counted


def judge(a: dict, samples: list[dict], logs: list[Path], clicks: list[tuple[float, str, str]],
          wins: list[tuple[float, float]], on_map_s: float, folder: Path | None = None,
          logs_dir: Path | None = None) -> dict:
    """The session's score and rule report (evidence keys "score", "ask_score", "rules").
    A local game in it (offline, bots) breaks "official server" and leaves no score."""
    d = load(folder)
    shots: list[tuple[float, str]] = []
    moved: dict[float, str] = {}  # a moving one's key (coach.dmfault)
    stopped: dict[float, int] = {}  # stop to shot, ms
    first = dmshots.first(logs, wins, samples, shots, stopped, moved, (dead := dmdead.spans(a, samples)))  # the strip's speed replay
    sp = dmside.plan(a, samples, shots, clicks, wins, d["guns"])  # one rifle per side (coach.dmside)
    by, gun, mine = sp.by, sp.gun, sp.mine
    own = [by[g] for g in by if g in mine]
    bc = dmbursts.count(clicks, samples, wins)  # presses, bursts, bullets... (coach.dmbursts)
    local = local_games(wins, logs_dir)
    maps = dmmaps.score(a, samples, shots, clicks, wins, lambda b, f, c, w: _checks(d["rule"], mine, sp.relabel(b, w), f, c), bool(local))
    sp.mark(maps)
    past, tap = history.load(), d["rule"] == "tap"
    if tap:
        first = dmnokill.first(first, maps, samples, wins, logs, dead)
    checks, kills, n_counted = _checks(d["rule"], mine, by, first, bc)
    hs = {"hs_pct": dmhs.pct(own)} | ({"hs_baseline": dmhs.baseline(a, past)} if tap else {})
    if tap:  # his headshots, next to the counter-strafe check (coach.dmhs)
        checks.append(dmhs.check(hs["hs_pct"], hs["hs_baseline"], dmhs.hard(a, past)))
    judged = [c["ok"] for c in checks if c["ok"] is not None]
    checks.append(_check("offline games (bots, not Valve's DM)", local, 0, False))
    opened = dmrate.count(by, shots)  # kills and first shots by opening (coach.dmrate)
    checks += [c for c in [dmrate.check(opened)] if c]
    rules = {"rule": d["rule"], "guns": d["guns"], "gun": gun, "sides": sp.sides, "side": sp.side, "kills": kills, "counted": n_counted,
             "by_gun": {g: c[0] for g, c in by.items()}, "first_shots": first.get("first_shots", 0),
             **bc, "moving_pct": first.get("moving_pct"), **{k: first.get(k) for k in ("moving_ws_pct", "moving_ad_pct")},
             "stop_to_shot_ms": first.get("median_stop_to_shot_ms"), "counter_stop_ms": first.get("median_counter_stop_ms"),
             "release_stop_ms": first.get("median_release_stop_ms"), "checks": checks, "kept": False if local else all(judged) if judged else None, **opened, **hs, **dmdead.keep(dead, first), **dmfollow.keep(first)}
    per10 = SECS / on_map_s if on_map_s >= MIN_SECS and not local else None
    raw = round(n_counted * per10, 1) if per10 else None
    if (score := dmcounter.gate(raw, checks)) != raw:  # counter-strafes broken: under the gate
        rules["held_from"] = raw
    rules["raw_10min"] = round(kills * per10, 1) if per10 else None
    rules["lost"] = {g: c[0] for g, c in by.items() if g not in mine}  # off-list guns
    if d["rule"] == "hs" and (body := sum(k - h for k, h, _ in own)):
        rules["lost"]["not headshots"] = body
    if d["rule"] == "tap":
        rules["lost"] |= dmopen.lost(own)
    if d["rule"] == "tap":  # the live warnings (coach.dmhint)
        rules["moving_n"] = sum(c == "moving" for _, c in shots)
        if last := recent(shots, moved):
            rules["recent"] = last
        rules["last_shots"] = last_shots(shots, moved, stopped)  # tools/dmstrip.py
    if d["rule"] == "tap":  # each map's moving target (coach.dmstep)
        dmstep.mark(maps, dmstep.last(a, past), bool(local))
    rules["maps"] = maps  # each DM map on its own, and the weekly block's maps (coach.dmmaps)
    if (week := dmmaps.weekly(a, maps)) is not None:
        rules["weekly"] = week
    if hand := dmoffgun.in_hand(a, samples):  # the gun in his hands now: the spawn warning (coach.dmoffgun)
        rules["in_hand"] = hand
    return {"score": score, "ask_score": False, "rules": rules,
            "moving_at": dmspots.moving_at(a, shots, samples),  # strafe spots (coach.strafeseed)
            "menu": bool(samples) and not samples[-1].get("map")}  # in CS2's menu now (coach.dmblock)


def report(rules: dict) -> str:
    """One line for the review: each check measured, kept or broken, raw kills per 10 minutes
    and the kills that did not count by reason (off-list guns by name, or not headshots)."""
    parts = []
    for c in rules.get("checks") or []:
        if c.get("value") is not None:
            sign = ">=" if c.get("higher") else "<="
            how = "info, target" if c.get("info") else "kept," if c["ok"] else "BROKE,"
            of = f"{c['n']} of {c['of']} bursts; " if "of" in c else ""  # a one-burst swing shows (dmbursts)
            parts.append(f"{c['what']} {c['value']} ({of}{how} {sign} {c['limit']})")
    head = f"rule {rules.get('rule')}{dmside.label(rules)}, {rules.get('counted', 0)}/{rules.get('kills', 0)} kills counted"
    out = head + (": " + "; ".join(parts) if parts else ": nothing measured") + dmbursts.line(rules)
    if (raw := rules.get("raw_10min")) is not None:
        out += f"; raw {raw}/10min"
    if lost := rules.get("lost"):  # which rule took the kills away
        out += f"; lost {sum(lost.values())} to: " + ", ".join(f"{g.removeprefix('weapon_')} {k}" for g, k in lost.items())
    return out + dmhs.line(rules) + dmrate.line(rules) + dmcounter.line(rules) + dmmaps.line(rules) + dmstep.line(rules) + dmdead.line(rules) + dmfollow.line(rules)


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
