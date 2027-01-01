"""Strafe drill spots seeded from his match moving shots (session review idea 1797584299-2: 70
kills lost to moving openings, while the strafe drill used fixed spots from his match deaths).

coach.analyze keeps where he stood and looked at each moving first shot of a match ("moving_at"
in its report, coach.matchmoving). Deathmatch was the first source, but it never had a place:
GSI sends no position for one's own player, so no spot was ever seeded. For the strafe session
of a map: the shots of every match report on it (no date window, as the lost-duel spots),
grouped (RADIUS units: the shot with the most others that near is a group's centre, its
neighbours the group, MIN_SHOTS or more), the PER_MAP biggest groups. Each one is a spot at the
shot of the group whose view agrees with the most others (within AGREE_DEG): his place and view
there, his most used gun of the group (else FALLBACK_GUN), and a killer with an AK and no
place, since the shot says nothing of an enemy. The StrafeDrill plugin traces along his view
for the bot's place (StrafeDrill.Seed.cs). A seed starts at weight WEIGHT in the weak-spot
weighting (pick 1797508443-3), so it comes up first, and goes back to 1 once he wins it clean;
one within RADIUS of a past clean win at a seed (history's strafe rows, "seed") starts at 1.

The spot's extra fields: "seed": [x, y, z] (his place), "weight" (the start weight); the
plugin's rows carry "seed" too. Only the real session gets seeds (folder OUT): the self-test
stages one of its own, from a staged test spot (test_stage). The real session also gets his open
peeks spots (idea 1797601701-3, coach.strafepeek), counter-strafe only."""
from __future__ import annotations

import json
import math
import time
from collections import Counter
from datetime import date
from pathlib import Path

from coach import (history, setups, strafebig, strafeblocked, strafecue, strafedrill, strafefollow, strafehit, strafekinds, strafegoal, strafelate, strafelevel,
                   strafecover, strafepeek, straferhythm, strafeshown, strafespray, strafestill, strafetaps, strafetoward,
                   strafeunseen)
from coach.peekreplay import RIFLES, classname, limit
from coach import strafeearly, strafehold, strafetapgun, strafewide

RADIUS = 200.0      # units: one group; also a past clean win's reach
MIN_SHOTS = 3       # shots for a group
PER_MAP = 3         # groups a map
AGREE_DEG = 30.0    # views this close agree
WEIGHT = 3.0        # a new seed's start weight
FALLBACK_GUN = "weapon_ak47"
ARMOUR = {"health": 100, "armor": 100, "helmet": True}
TEST_LAPS = 5       # the self-test's laps: its A-D half (laps x spots / 2 reps) holds the close pistol streak
#                     (up to 8 reps), the long, seed and peeks reps and the 2 unseen ones (4 laps: 12 reps, too few)
TEST_SHOW = ("spot", "label", "kind", "result", "speed", "limit", "moving", "dist", "weight",  # the self-test's e2e log
             "stop", "tap_ms", "late_ms", "up_ms", "early_ms", "real_tap", "hud_result", "test_late", "event",  # test_late: the staged late rep (StrafeDrill.LateTest.cs)
             "tap_dist", "tap_wait_s", "tap_wall", "tap_end", "tap_before",  # where a tap rep's bot stood (coach.strafetaps); strafeopening
             "tap_reach", "test_reaches",  # its spot's room (coach.strafetaps)
             "toward", "off_rep", "seen_off_deg", "shot_off_deg", "cover", "cover_u", "through_wall", "head_dmg", "head_usual")
TEST_SHOW += strafehold.FIELDS + strafewide.FIELDS
GUNS = (RIFLES - {"weapon_awp"}) | {"weapon_" + p for p in strafedrill.PISTOLS}


def shots(mp: str, matches: list[dict]) -> list[dict]:
    """His moving first shots in the match reports of `mp`, each with a place and a view."""
    return [s for m in matches if m.get("map") == mp for s in m.get("moving_at") or []
            if len(s.get("pos") or ()) == 3 and len(s.get("fwd") or ()) == 3]


def groups(pts: list[dict]) -> list[list[dict]]:
    """The PER_MAP biggest groups of MIN_SHOTS or more, biggest first."""
    left, out = list(pts), []
    while left and len(out) < PER_MAP:
        near = [[q for q in left if math.dist(p["pos"], q["pos"]) <= RADIUS] for p in left]
        g = max(near, key=len)
        if len(g) < MIN_SHOTS:
            break
        out.append(g)
        left = [q for q in left if q not in g]
    return out


def _deg(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b)) / ((math.hypot(*a) * math.hypot(*b)) or 1)
    return math.degrees(math.acos(max(-1.0, min(1.0, dot))))


def spot(g: list[dict], mp: str, weight: float = WEIGHT) -> dict:
    """The group's spot: the shot whose view agrees with the most others."""
    s = max(g, key=lambda p: sum(_deg(p["fwd"], q["fwd"]) <= AGREE_DEG for q in g))
    fx, fy, fz = s["fwd"]
    ang = [round(-math.degrees(math.asin(max(-1.0, min(1.0, fz)))), 1), round(math.degrees(math.atan2(fy, fx)), 1)]
    guns = Counter(c for p in g if (c := classname(p.get("gun"))) in GUNS)
    gun = guns.most_common(1)[0][0] if guns else FALLBACK_GUN
    pos = [round(c, 1) for c in s["pos"]]
    return {"map": mp, "label": f"Match ×{len(g)}", "seed": pos, "weight": weight,
            "me": {"weapon": gun, **ARMOUR, "pos": pos, "ang": ang},
            "killer": {"weapon": FALLBACK_GUN, **ARMOUR}, "killer_frames": [],
            "dist": 0, "limit": limit(gun), "react_s": 0.3}


def won(mp: str, rows: list[dict]) -> list[list[float]]:
    """The seeds of `mp` he won clean at (history's strafe rows)."""
    return [x["seed"] for r in rows if r.get("drill") == "strafe" for x in r.get("rows") or []
            if x.get("map") == mp and x.get("clean") and len(x.get("seed") or ()) == 3]


def seeds(mp: str, path: Path | None = None) -> list[dict]:
    """The seeded spots of `mp` from the match reports; past wins from the history (`path`: history.HISTORY)."""
    clean = won(mp, history.load(path))
    out = []
    for g in groups(shots(mp, setups.load_matches())):
        s = spot(g, mp)
        if any(math.dist(s["seed"], c) <= RADIUS for c in clean):
            s["weight"] = 1.0
        out.append(s)
    return out


def maps(candidates: list[str], folder: Path = strafedrill.OUT) -> list[str]:
    """Those of `candidates` with spots: from his matches, or (the real drill) seeded."""
    return [m for m in candidates if m in strafedrill.maps([m], folder) or (folder == strafedrill.OUT and seeds(m))]


def session(mp: str, folder: Path = strafedrill.OUT, laps: int = 0, w_block: bool | None = None,
            start_spot: int = 0, counter_target: int | None = None, click_level: int | None = None, day: str | None = None, tap_gun: dict | None = None) -> dict:
    """strafedrill.session plus the map's seeds (only the real drill, folder OUT), and "w_block": the
    W reps as the session's second half, once his A-D gate passed (None: ask the tracker). `start_spot`
    (coach.history.resume after a crash) is ignored: the plugin draws each spot at random by its weight
    (StrafeDrill Model.cs Tally), so there is no order to go on from. "counter_target": the COUNTERs that
    end it (None: coach.strafegoal's next for the real drill, 0 for another folder); "click_level": the tap to shot ms a FAST must beat (coach.strafelevel, the same).
    "day": today, for the opening once a day (coach.strafeopening; "" for another folder: none kept).
    "tap_gun": the tap reps' rifle (None: coach.strafetapgun's for the real drill, absent: the spot's own)."""
    f = strafedrill.spot_file(mp, folder)
    ss = json.loads(f.read_text()) if f.exists() else []
    real = folder == strafedrill.OUT
    tap_gun = tap_gun or (strafetapgun.pick() if real else None)
    return {**({"tap_gun": tap_gun} if tap_gun else {}), "laps": laps, "spots": ss + (seeds(mp) + strafepeek.spots(mp) if real else []),
            "w_block": strafekinds.unlocked() if w_block is None else w_block,
            "counter_target": counter_target if counter_target is not None else strafegoal.target() if real else 0,
            "click_level": click_level if click_level is not None else strafelevel.start() if real else 0,
            "day": day if day is not None else date.today().isoformat() if real else ""}


def test_stage(tmp: Path, n: int) -> dict:
    """strafedrill.test_stage plus one seed: at the staged spot with the longest view (a match
    start's view can meet a wall 30 u away: bot e2e 2026-12-18), looking at its killer's eyes,
    with no killer place."""
    opts = strafedrill.test_stage(tmp, n) | {"w_block": True, "laps": TEST_LAPS, "counter_target": strafegoal.TEST_TARGET,
                                              "click_level": strafelevel.START, "day": f"test {time.time()}", "tap_gun": strafetapgun.gun(strafetapgun.TEST_GUN)}
    f = strafedrill.spot_file(strafedrill.TEST_MAP, opts["folder"])
    ss = json.loads(f.read_text())
    src = max(ss, key=lambda s: s.get("dist") or 0)
    me, k = src["me"], src["killer"].get("pos") or src["killer_frames"][-1][1:4]
    ss.append(strafepeek.stage(ss))  # his open peeks spot (coach.strafepeek)
    d = [b - a for a, b in zip(me["pos"], k)]
    ang = [round(-math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), 1), round(math.degrees(math.atan2(d[1], d[0])), 1)]
    ss.append({"map": strafedrill.TEST_MAP, "label": "Seed", "seed": me["pos"],
               "weight": WEIGHT, "me": {**me, "ang": ang}, "killer": {"weapon": FALLBACK_GUN, **ARMOUR},
               "killer_frames": [], "dist": 0, "limit": src["limit"], "react_s": 0.3})
    f.write_text(json.dumps(ss))
    return opts


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """strafedrill.score plus "peek_counter": counter_pct per peeks spot (coach.strafepeek), the late taps (coach.strafelate)."""
    taps, rs = strafetaps.score(rs), strafetaps.out(rs)  # the tap-and-click opening: out of the gate
    reps = [r for r in rs if "result" in r and (wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins))]
    base = strafedrill.score(strafeblocked.judged(rs), wins, slack)  # a blocked rep is no rep (coach.strafeblocked)
    return (base | strafepeek.score(reps) | strafelate.score(reps, base) | strafefollow.score(reps) | strafeunseen.score(rs, reps)
            | strafeblocked.score(reps) | strafecue.score(reps) | strafegoal.score(rs, reps) | strafelevel.score(reps) | strafehit.score(reps)
            | strafespray.score(reps) | strafetoward.score(rs) | strafecover.score(reps) | taps)


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    seeded = [r for r in reps if r.get("seed")]
    return [*strafedrill.test_checks(reps), *strafepeek.checks(reps), *strafebig.checks(reps), *strafelate.checks(reps),
            *strafeearly.checks(reps),
            *strafehold.checks(reps),
            *strafefollow.checks(reps), *strafeunseen.checks(reps), *strafeblocked.checks(reps), *strafecue.checks(reps),
            *strafestill.checks(reps), *strafespray.checks(reps), *strafegoal.checks(strafetaps.out(reps)), *strafelevel.checks(strafetaps.out(reps)), *strafehit.checks(reps),
            *strafetaps.checks(reps), *strafetapgun.checks(reps), *strafetoward.checks(reps), *straferhythm.checks(reps), *strafecover.checks(reps), *strafeshown.checks(reps),
            ("a DM seed was played: the bot placed by a trace along his view (its distance traced), first at weight 3",
             bool(seeded) and seeded[0].get("weight") == WEIGHT and all((r.get("dist") or 0) > 0 for r in seeded))]
