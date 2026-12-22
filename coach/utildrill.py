"""Utility drill on our own server: his match flashes, HEs and molotovs, against the enemies who stood there.

coach.throws.targets keeps, for each flash, HE and molotov of his demos, the enemies alive
near its burst (where they stood, which way they looked) and what it did ("match": enemy
blind seconds or damage, "team": the same on his own team and himself). The throws group
into spots like coach.nadedrill's lineups (same side and kind, bursts within LAND_R). Of a
group, the throw with the most enemies near (then the best match result) gives the spot
its bots and its target. A group with no enemy near is no spot: nothing to hit.

The UtilityDrill plugin stands him where he threw, facing the burst, with that nade. Frozen
T bots stand where the enemies stood, looking where they looked. He may move and throw
from anywhere: the drill is what the nade does, not the lineup (that is the nades drill).
The plugin sums what it did: the bots' blind seconds, or the damage on them (a molotov's
over its whole burn); his own blindness or damage counts against it. A throw is useful at
the spot's "need" or more (NEED); a flash that blinded him SELF_FAIL_S or more is wasted
whatever it did, its own fail ("self_fail"; review 1797520807: 9.1 s self-blind on first throws). The first throw at a spot counts; F6 again, F7 next.
It runs until the clock (review 1797520807: 5 spots, one lap, over after 2 of 15 minutes):
after the last spot, another lap of the spots not cleared (useful twice in a row), those
whose first throw was wasted first; all cleared, all again. Only a self-test has laps.
Each throw's "release" is how he let it go, read as the projectile appears (review
1797520807: 57% of first actions moving, the nade takes 1.25x his velocity, landings
scattered 575-870 units): ground speed, in the air, crouched, eye pitch and yaw; a wasted
throw's HUD says "MOVING 143 u/s". score() counts the first throws released moving.
"eyes_off" is how far a bot looked off its placed yaw at the burst, degrees (the most of the
spot's bots): a flash blinds by where the eyes look, so over EYES_OFF its scores are wrong.
After a throw the next try at the spot shows the match target and how far off he was; F8 his
match angles, that throw not counted ("try", "shown", "target", "land_off": coach.utiltarget).
The spots go farthest behind his match throw first, one behind it twice a lap (coach.utilgap).
A flash spot thrown useful 3 times in a row gets bots that turn away (coach.utilreact).
His last useful throw at a spot shows as a blue ring and dot to repeat (coach.utilrepeat).
Plugin rows in csgo/utilitydrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "nade", "first", "hit", "self", "value",
     "need", "useful", "self_fail", "result": "useful|wasted", "how", "match", "bots",
     "bots_placed", "eyes_off", "land",
     "release": {"speed", "air", "duck", "pitch", "yaw", "pos"}, "release_t", "secs", "lap", "streak",
     "cleared", "try", "shown", "target", "land_off": {"u", "long", "left", "up"}, "again",
     "repeat", "rel_off": {"u", "dyaw", "dpitch"}}
    {"t", "session", "map", "event": "complete|timeup", "throws", "spots", "laps", "cleared",
     "self_blind_first", "test"}

score(): useful_pct of the first throws; moving_first, release_speed (median u/s);
land_off_first, land_off_retry (median units off the match burst).

    python -m coach.utildrill          # write data/util/util_<map>.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import nadedrill, setups, skipped, utilbig, utilgap, utilreact, utilrepeat, utiltarget
from coach.keyscfg import keys_cfg
from coach.paths import ROOT
from coach.peekreplay import pretty
from coach.throws import RANGE
from coach.xhairreplay import TEST_MAP, median, test_spots

OUT = ROOT / "data" / "util"
CLIENT_CFG = "cs2coach_util"
KINDS = ["flashbang", "hegrenade", "molotov"]
NEED = {"flashbang": 2.0, "hegrenade": 25.0, "molotov": 20.0}   # blind seconds, damage: a useful throw
UNIT = {"flashbang": "s blind", "hegrenade": "HP", "molotov": "HP"}
SELF_FAIL_S = 0.5   # a flash that blinds him this long is wasted (plugin Effect.SelfFailS)
RELEASE = ("speed", "air", "duck", "pitch", "yaw")   # a row's "release" (plugin Release.Row)
EYES_OFF = 10.0   # degrees: a bot looking further off its yaw (placed, or turned: utilreact) at the burst fails the self-test


def _best(g: list[dict]) -> dict:
    return max(g, key=lambda t: (len(t.get("enemies") or []), (t.get("match") or {}).get("hit", 0)))


def spot(mp: str, g: list[dict]) -> dict:
    t = _best(g)
    k = nadedrill.kind(t["nade"])
    x, y, z, yaw, pitch = t["from"]
    m = t.get("match") or {}
    return {"map": mp, "nade": k, "weapon": nadedrill.weapon(k, t["side"]), "side": t["side"],
            "label": f"{t['side']} {nadedrill.NAMES[k]} from {pretty(t.get('place'))}", "count": len(g),
            "pos": [x, y, z], "ang": [pitch, yaw], "land": t["land"], "vel": t.get("vel") or [0.0, 0.0, 0.0],
            "bots": t["enemies"], "match": m.get("hit", 0.0), "match_team": m.get("team", 0.0),
            "need": NEED[k], "unit": UNIT[k], "round": t.get("round")}


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots, the most repeated first (then flashes, HEs, molotovs)."""
    by_map: dict[str, list[dict]] = {}
    for m in matches:
        if m.get("map"):
            by_map.setdefault(m["map"], []).extend(
                t for t in m.get("throws") or [] if t.get("nade") in RANGE and t.get("enemies"))
    out = {}
    for mp, ts in sorted(by_map.items()):
        ss = sorted((spot(mp, g) for g in nadedrill.groups(ts)), key=lambda s: (-s["count"], KINDS.index(s["nade"])))
        if ss:
            out[mp] = ss
    return out


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"util_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/util/util_<map>.json for every map with a throw that had enemies near."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return (keys_cfg("utility", "utildrill", "util", "this spot again")
            + 'bind "F8" "css_util_show"\n'
            + 'echo "[cs2-coach] utility: F8 = your match angles (that throw does not count)"\n')


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 0, per_side: int = 4, tries: int = 2,
            past: list[dict] | None = None, start_spot: int = 0) -> dict:
    """The drill part of the plugin's session.json: the `per_side` most repeated spots of
    each side, the farthest behind his match throw first (coach.utilgap; `past`: the plugin's
    rows so far, None: read them); `tries` throws a spot (the first counts); `laps` 0: until the clock.
    `start_spot` (coach.history.resume after a crash) is ignored: the order is rebuilt from his rows, the
    crashed session's too, so its index would point at another spot; and the drill ended 2026-12-18."""
    ss = skipped.read("UtilityDrill", mp, spot_file(mp, folder))
    pick = [s for side in ("T", "CT") for s in [x for x in ss if x["side"] == side][:per_side]]
    rows = utilgap.past_rows(mp) if past is None else past
    pick = utilrepeat.best(utilreact.run(utilgap.order(utilgap.last(pick, rows)), rows), rows)
    return {"laps": laps, "tries": tries, "spots": pick}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """useful_pct of the first throws; the flashes' blind seconds and the damage."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "useful" in r and inside(r)]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    first = [r for r in reps if r.get("first")]
    good = sum(bool(r["useful"]) for r in first)

    def of(k: str) -> float | None:
        return median([r["value"] for r in first if r.get("nade") == k and isinstance(r.get("value"), (int, float))])
    speeds = [r["release"]["speed"] for r in first if isinstance(r.get("release"), dict) and "speed" in r["release"]]
    return {
        "throws": len(reps), "tried": len(first), "useful": good,
        "useful_pct": round(100 * good / len(first), 1) if first else None,
        "flash_s": of("flashbang"), "he_dmg": of("hegrenade"), "molotov_dmg": of("molotov"),
        "beat_match": sum(r.get("value", 0) > (r.get("match") or 0) for r in first),
        "laps": max((r.get("lap") or 1 for r in reps), default=0),
        "self_fails": sum(bool(r.get("self_fail")) for r in first),
        "self_blind_first": round(sum(r.get("self") or 0 for r in first if r.get("nade") == "flashbang"), 1),
        "moving_first": sum(v > nadedrill.MOVING for v in speeds), "release_speed": median(speeds),
        "cleared": len({r.get("spot") for r in reps if r.get("cleared")}),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    } | utiltarget.score(reps) | utilreact.score(reps) | utilrepeat.score(reps)


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def _replayable(s: dict) -> tuple:
    """Spots the plugin's throw reproduces first: his match throw did something, it stood
    still (coach.nadetest._replayable), fewer bots (the test server's slots)."""
    return (s["match"] <= 0, math.hypot(*(s.get("vel") or [0.0, 0.0])[:2]) > nadedrill.MOVING, len(s["bots"]))


def test_stage(tmp: Path, n: int) -> dict:
    """`n` spots of TEST_MAP into tmp/util/: the most _replayable of each kind first (a flash,
    an HE, a molotov: each scored on the server), then the rest; two tries a spot, two laps
    (the second: the spots not cleared). The plugin throws for the bot, every other first
    throw 20 degrees off (from the first; exact where the bots react: utilreact.seed)."""
    ranked = sorted(test_spots(spot_file(TEST_MAP), spots), key=_replayable)
    first: dict[str, dict] = {}
    for s in ranked:
        first.setdefault(s["nade"], s)
    ss = (list(first.values()) + [s for s in ranked if s not in first.values()])[:n]
    # His match enemies may stand at the edge of it (Long Doors' fire: 4 HP; the Bombsite B HE:
    # 2 HP at 290 u, the replay's burst 62 u off, 353 u from him: out of its reach), and the
    # plugin pins its bots: one of the molotov's and the HE's bots stands where it landed.
    near = [first[k] for k in ("molotov", "hegrenade") if k in first]
    ss = [s | {"bots": [[*s["land"], s["bots"][0][3]], *s["bots"][1:]]}
          if any(s is x for x in near) and s.get("land") and s.get("bots") else s for s in ss]
    (tmp / "util").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "util").write_text(json.dumps(ss))
    return {"folder": tmp / "util", "laps": 2, "tries": 2, "per_side": n, "past": utilrepeat.seed(utilreact.seed(ss), ss)}


def requeued(throws: list[dict]) -> bool:
    """Lap 2 took the spots lap 1 did not clear (all of them, if lap 1 cleared all), a
    wasted first throw's spot first, and no throw of it counted as a first throw."""
    one, two = ([r for r in throws if r.get("lap") == k] for k in (1, 2))
    spots = {r["spot"] for r in one}
    left = spots - {r["spot"] for r in one if r.get("cleared")} or spots
    wasted = {r["spot"] for r in one if r.get("first") and not r.get("useful")} & left
    return bool(two) and {r["spot"] for r in two} == left and (not wasted or two[0]["spot"] in wasted) \
        and not any(r.get("first") for r in two)


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    throws = [r for r in reps if "useful" in r]
    kinds = sorted({r["nade"] for r in throws})
    return [("a throw blinded or hurt a bot", any(r["hit"] > 0 for r in throws)),
            (f"each kind ({', '.join(kinds)}) blinded or hurt a bot",
             bool(kinds) and all(any(r["hit"] > 0 for r in throws if r["nade"] == k) for k in kinds)),
            ("every throw's burst was found", bool(throws) and all(r.get("how") != "timeout" for r in throws)),
            ("the bots stood where the enemies did", bool(throws) and all(r.get("bots_placed") for r in throws)),
            ("lap 2: the spots not cleared, a wasted one first", requeued(throws)),
            ("a self-flash is its own fail", self_fails_ok(throws)),
            ("every throw says how he released it", released(throws)),
            ("the bots looked where the enemies did", bool(throws) and all(r.get("eyes_off", 360) <= EYES_OFF
                                                                          for r in throws)),
            ("a spot behind the match came again in its lap, only then", utilgap.served(throws))] + utiltarget.checks(throws) + utilreact.checks(throws) \
        + utilrepeat.checks(throws) + utilbig.checks(throws)


def released(throws: list[dict]) -> bool:
    """Every row has a "release" with his speed, air, duck and eye angles."""
    return bool(throws) and all(isinstance(r.get("release"), dict) and all(k in r["release"] for k in RELEASE)
                                for r in throws)


def self_fails_ok(throws: list[dict]) -> bool:
    """Every row says self_fail, and it is a wasted flash that blinded him SELF_FAIL_S or more."""
    return bool(throws) and all("self_fail" in r for r in throws) and all(
        r["nade"] == "flashbang" and r.get("self", 0) >= SELF_FAIL_S and not r["useful"]
        for r in throws if r["self_fail"])


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
