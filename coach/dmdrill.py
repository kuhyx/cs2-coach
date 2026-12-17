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
               held mouse1 (a hold past SPRAY_S fires a 6th rifle bullet: past the burst)
  csgo/logs/   a server log CS2 starts for each game it hosts itself (cs2ctl's
               listenserver.cfg: log on): one in the session is an offline game with bots,
               not Valve's DM (GSI reports both as mode deathmatch): no score then

His guns: the ones he kills with and opens fire with in his matches (coach.analyze's
kill_weapons and first_shot_weapons; lost duels' guns if a report predates them), at
most MAX_GUNS, no snipers, shotguns or zeus (a DM rule is about rifles and pistols).

The rule: whichever of his two shooting habits is further off its target in
coach.report.TARGETS. Moving first shots far above 15 %: "tap" (stop, then tap or burst,
never more than BURST_MAX bullets). Headshots far under 40 %: "hs" (only headshot kills
count, no spray past BURST_MAX). Either way: his own guns.

judge() gives the session's score, kills_10min (kills with his guns, headshot kills only
under "hs", only kills opened from a stop under "tap", per 10 live minutes in DM), and "rules": each check with its value, its limit and
whether he kept it. coach.history keeps it per session, coach.review reports it.
Under "tap" also his counter-strafed share of the stops from movement (review 1797514568:
released stops pass the rule but slide into moving shots): "info" (not in "kept") until
counter_hard() finds HARD_AFTER DM sessions in a row with moving first shots kept.

    python -m coach.dmdrill          # write data/dm/dm.json

The live hint and warning (the lock's strip) are in coach.dmhint.
"""
from __future__ import annotations

import bisect
import json
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from coach import history, paths, setups
from coach.dmhint import MOVING, hint, recent  # noqa: F401  (hint: practice.live)
from coach.inputs import analyze_log_window
from coach.paths import ROOT
from coach.peekreplay import classname
from coach.report import TARGETS
from coach.session_math import on_live

OUT = ROOT / "data" / "dm"
FILE = "dm.json"
MAX_GUNS = 3
BURST_MAX = 5
SECS = 600
MIN_SECS = 60                 # fewer seconds in DM: no kills_10min
FALLBACK = "weapon_ak47"
NOT_DM = {"awp", "ssg08", "g3sg1", "scar20", "nova", "xm1014", "mag7", "sawedoff", "taser"}
SPRAY_S = 0.5                 # mouse1 held this long: a 6th bullet at 600 rpm (AK, M4), past the burst
SEMI = {f"weapon_{w}" for w in ("glock", "hkp2000", "usp_silencer", "p250", "fiveseven", "tec9",
                                "deagle", "elite", "revolver", "ssg08", "awp")}  # a hold is one shot
MOVING_MAX = TARGETS["moving_first_shots_pct"][0]   # % first shots on the move
HS_MIN = TARGETS["hs_pct"][0]                        # % headshot kills
SPRAY_MAX = 10.0              # % of his bursts that may run long
GUNS_MIN = 80.0               # % of his kills with his guns
COUNTER_MIN = 30.0            # % counter-strafed of his stops from movement (counter, release, moving)
HARD_AFTER = 3                # DM sessions in a row with moving first shots kept: the counter check counts
MOVING_CHECK = "first shots on the move (%)"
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


def _mean(matches: list[dict], key: str) -> float | None:
    vals = [m[key] for m in matches if isinstance(m.get(key), (int, float))]
    return round(statistics.fmean(vals), 1) if vals else None


def rule(matches: list[dict]) -> tuple[str, dict]:
    """("tap" | "hs", why): the habit further off its target (a relative gap)."""
    moving, hs = _mean(matches, "moving_first_shots_pct"), _mean(matches, "hs_pct")
    t_mv, t_hs = TARGETS["moving_first_shots_pct"][0], TARGETS["hs_pct"][0]
    gap_tap = round((moving - t_mv) / t_mv, 2) if moving is not None else None
    gap_hs = round((t_hs - hs) / t_hs, 2) if hs is not None else None
    pick = "hs" if gap_hs is not None and (gap_tap is None or gap_hs > gap_tap) else "tap"
    return pick, {"moving_first_shots_pct": moving, "hs_pct": hs, "gap_tap": gap_tap, "gap_hs": gap_hs}


def setup(matches: list[dict]) -> dict:
    r, why = rule(matches)
    return {"guns": guns(matches), "rule": r, "why": why}


def dm_file(folder: Path = OUT) -> Path:
    return folder / FILE


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/dm/dm.json from all his matches (none: nothing written)."""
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
        return setup([])


# ---- judging a session from GSI and the input log

def gun_kills(a: dict, samples: list[dict], shots: list[tuple[float, str]] | None = None) -> dict[str, list[int]]:
    """{gun: [kills, headshot kills, kills opened on the move]} in DM: each rise of the GSI
    counters goes to the gun in his hands in that post (GSI posts within half a second of the
    kill), and to the last first shot before it (`shots`: (unix time, class), in time order)."""
    out: dict[str, list[int]] = {}
    prev: tuple[int, int] | None = None
    ts = [t for t, _ in shots or []]
    for s in samples:
        k, h = s.get("kills"), s.get("rhs")
        if not s.get("me") or not on_live(a, s) or not isinstance(k, int):
            prev = None
            continue
        h = h if isinstance(h, int) else 0
        if prev is not None and k > prev[0]:
            c = out.setdefault(str(s.get("gun") or "?"), [0, 0, 0])
            c[0] += k - prev[0]
            c[1] += max(0, h - prev[1])
            i = bisect.bisect_right(ts, s["t"])  # no first shot logged before it: not judged
            c[2] += k - prev[0] if i and shots[i - 1][1] == "moving" else 0
        prev = (k, h)
    return out


def bursts(clicks: list[tuple[float, str, str]], samples: list[dict]) -> tuple[int, int]:
    """(bursts, sprays): mouse1 holds with a gun that fires while held, and those held past
    SPRAY_S."""
    ts, held, gun = [], [], None
    for s in samples:  # the gun in his hands at each post (the last one known)
        gun = s.get("gun") or gun
        ts.append(s["t"])
        held.append(gun)
    n = long = 0
    down = None
    for t, kind, code in clicks:
        if code != "1":
            continue
        if kind == "b+":
            down = t
        elif down is not None:
            i = bisect.bisect_right(ts, down)
            if (held[i - 1] if i else None) not in SEMI:
                n += 1
                long += t - down >= SPRAY_S
            down = None
    return n, long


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


def counter_hard(past: list[dict]) -> bool:
    """The tap rule's second stage: HARD_AFTER verified DM sessions in a row (of those that
    measured it) kept moving first shots within MOVING_MAX, once is enough."""
    run = 0
    for x in past:
        ev = x.get("evidence") or {}
        for c in (ev.get("rules") or {}).get("checks") or [] if x.get("drill") == "dm" and ev.get("verified") else []:
            if c.get("what") == MOVING_CHECK and c.get("ok") is not None:
                run = run + 1 if c["ok"] else 0
                if run >= HARD_AFTER:
                    return True
    return False


def judge(a: dict, samples: list[dict], logs: list[Path], clicks: list[tuple[float, str, str]],
          wins: list[tuple[float, float]], on_map_s: float, folder: Path | None = None,
          logs_dir: Path | None = None, past: list[dict] | None = None) -> dict:
    """The session's score and rule report (evidence keys "score", "ask_score", "rules").
    A local game in it (offline, bots) breaks "official server" and leaves no score."""
    d = load(folder)
    mine = set(d["guns"])
    shots: list[tuple[float, str]] = []
    first = analyze_log_window(logs, wins, shots) or {}
    by = gun_kills(a, samples, shots)
    kills = sum(k for k, *_ in by.values())
    own = [by[g] for g in by if g in mine]  # under "tap" a kill counts only opened from a stop
    counted = sum(h if d["rule"] == "hs" else k - mv for k, h, mv in own)
    n, long = bursts(clicks, samples)
    checks = [_check("your guns (% of kills)", _pct(sum(k for k, *_ in own), kills), GUNS_MIN, True),
              _check("bursts past 5 bullets (%)", _pct(long, n), SPRAY_MAX, False)]
    if d["rule"] == "tap":
        checks.append(_check(MOVING_CHECK, first.get("moving_pct"), MOVING_MAX, False))
        cs = _check("counter-strafed stops (% of stops from movement)", first.get("counter_of_moving_stops_pct"), COUNTER_MIN, True)
        checks.append(cs if counter_hard(history.load() if past is None else past) else cs | {"info": True})
    else:
        checks.append(_check("headshot kills (%)", _pct(sum(c[1] for c in by.values()), kills), HS_MIN, True))
    judged = [c["ok"] for c in checks if c["ok"] is not None and not c.get("info")]
    local = local_games(wins, logs_dir)
    checks.append(_check("offline games (bots, not Valve's DM)", local, 0, False))
    rules = {"rule": d["rule"], "guns": d["guns"], "kills": kills, "counted": counted,
             "by_gun": {g: c[0] for g, c in by.items()}, "first_shots": first.get("first_shots", 0),
             "bursts": n, "checks": checks, "kept": False if local else all(judged) if judged else None}
    per10 = SECS / on_map_s if on_map_s >= MIN_SECS and not local else None
    score = round(counted * per10, 1) if per10 else None
    # the gap to the gate split into skill and rules (kuhy's picks 1797510961-3, 1797511038-3)
    rules["raw_10min"] = round(kills * per10, 1) if per10 else None
    rules["lost"] = {g: c[0] for g, c in by.items() if g not in mine}  # off-list guns
    if d["rule"] == "hs" and (body := sum(k - h for k, h, _ in own)):
        rules["lost"]["not headshots"] = body
    if d["rule"] == "tap" and (moving := sum(mv for *_, mv in own)):
        rules["lost"][MOVING] = moving
    if d["rule"] == "tap" and (last := recent(shots)):  # the live warning's window (coach.dmhint)
        rules["recent"] = last
    return {"score": score, "ask_score": False, "rules": rules}


def report(rules: dict) -> str:
    """One line for the review: each check measured, kept or broken, raw kills per 10 minutes
    and the kills that did not count by reason (off-list guns by name, or not headshots)."""
    parts = []
    for c in rules.get("checks") or []:
        if c.get("value") is not None:
            sign = ">=" if c.get("higher") else "<="
            how = "info, target" if c.get("info") else "kept," if c["ok"] else "BROKE,"
            parts.append(f"{c['what']} {c['value']} ({how} {sign} {c['limit']})")
    head = f"rule {rules.get('rule')}, {rules.get('counted', 0)}/{rules.get('kills', 0)} kills counted"
    out = head + (": " + "; ".join(parts) if parts else ": nothing measured")
    if (raw := rules.get("raw_10min")) is not None:
        out += f"; raw {raw}/10min"
    if lost := rules.get("lost"):  # which rule took the kills away
        out += f"; lost {sum(lost.values())} to: " + ", ".join(f"{g.removeprefix('weapon_')} {k}" for g, k in lost.items())
    return out


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
