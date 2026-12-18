"""Trade drill: a mate goes down next to him, trade his killer (plugins/TradeDrill).

kuhy's matches show few trades (coach.trades: 32 chances in 3 demos, he traded 3, missed 20).
Each chance of his matches (a mate died near him while he was alive) becomes a spot, per map,
as data/trades/trades_<map>.json: where he, the mate and the killer stood, his gun and the
killer's; only the chances where he or the killer saw the other in the match (coach.trades
"seen_s"), the rest were no trade he could make. The ones he let go (missed) or died in come first. The plugin puts the killer where
he stood on a random cue and drops the mate as his kill (the killfeed shows the killer's gun, a
headshot if the match's kill was one); he trades him at 1 HP. Each spot starts slow, the killer
holding 1 s; a trade brings full speed (coach.tradestage). A session serves the spots near to far, a farther band of
killer distance once 2 spots of the nearer are at full speed (coach.tradeband). Rows in
csgo/tradedrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "traded", "result": "traded|lost|missed_unseen (never saw
     him)|missed_noshot (saw him, no shot)|missed_late (shot, no kill in time)|knifed (killed him
     in a knifed rep: no trade)|traded_moving (killed him, his first shot on the move: no trade,
     coach.tradestop)|void (the killer died by another hand: not counted, coach.tradevoid)|lost_hit (died with no
     shot within 0.25 s of a hit that left him alive, coach.tradefollow)" ("missed" before),
     "secs" (cue to the end), "cue_s", "my_hits", "killer_placed", "dmg_dealt", "killer_hp_end" (null: dead),
     "saw_s" (cue to the killer first spotted by him), "first_shot_s" (cue to his first shot),
     "mate_feed" (the mate's death in the killfeed: the killer's gun, "ak47", or "suicide"), "match",
     "weapon", "killer_weapon", "run" (its spot's try in a row: a miss brings the spot again at once, up to
     3, plugins/TradeDrill/Model.cs Progress.Next), "hint" (the killer's mark showed, coach.tradehint),
     "killer_place" (his place name, "" until the spot's first cue), "stage" (0 slow, 1 full speed),
     "knifed" (the knife out over 0.3 s in the rep, coach.tradeknife), "speed", "limit", "moving", "stop",
     "stop_ms" (his first shot after the cue, coach.tradestop), "killer_armor", "killer_helmet" (the
     killer's as he fought: a 63 dmg USP hit that left him alive was a head hit his helmet took), "band",
     "open" (coach.tradeband), "lap" (coach.tradelap), "killer_died_by" (a void rep's {"by", "weapon", "s"}, else null),
     "killer_hp_after", "followup_s" (his first hit that left the killer alive: the HP after it, the time to his
     next shot, coach.tradefollow; "test_follow" on the self-test), "los_from_start", "swing_u" (does he
     see the killer's head; if not, how far to swing, coach.tradeswing)}
    {"t", "session", "map", "event": "ready", "build"}  (on each load: coach.pluginbuild)
    {"t", "session", "map", "event": "late_kill", "lap", "spot", "late_s"}  (he killed him within 2 s of a miss)
    {"t", "session", "map", "event": "timeup" ("complete" before laps, coach.tradelap), "lap", "cleared", "spots"}

score() gives traded_pct (the drill metric, full-speed reps only; held under the gate while a spot with 4+ of
them is under 34 %, coach.tradefloor), the median seconds to a full-speed
trade and to seeing the killer (saw_s), the slow stage's trades apart, the late kills, the knifed reps and
counter_pct and moving_pct of his first shots (coach.tradestop), traded_pct for each lap (coach.tradelap), the lost_hit
reps apart (coach.tradefollow), saw_s per spot with los and swing ("spot_sight", coach.tradeswing); void reps
count nowhere but "void".

    python -m coach.tradedrill          # write data/trades/trades_<map>.json
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from coach import (pluginbuild, setups, tradeband, tradefloor, tradefollow, tradehint, tradeknife, tradelap, tradeready,
                   tradestage, tradestop, tradeswing, tradevoid)
from coach.paths import ROOT
from coach.peekreplay import FALLBACK_GUN, classname, keys_cfg, limit, pretty
from coach.trades import TRADE_S
from coach.xhairscore import median

OUT = ROOT / "data" / "trades"
CLIENT_CFG = "cs2coach_tradedrill"
WINS_NEEDED = 2
MIN_REPS = 10                  # reps before traded_pct counts (unless the session ended)
REACT_S = 0.4                  # the killer stands still this long after the cue
MAX_SPOTS = 16                 # a map's spots, the worst first
TEST_MAP = "de_dust2"
TEST_KILLER_U = 150.0         # the self-test's killer: this far ahead of the bot playing him
ORDER = {"missed": 0, "died": 1, "mate_traded": 2, "traded": 3}


def spot(c: dict) -> dict:
    """A coach.trades chance as the plugin's spot."""
    gun = classname(c["me"].get("weapon")) or FALLBACK_GUN
    # the killer at 100 HP, 100 armor and a helmet, whatever he had in the match (kuhy, 2026-12-18, 7115864)
    return {
        "label": f"Mate down at {pretty(c.get('place'))}", "outcome": c["outcome"], "react_s": REACT_S,
        "headshot": bool(c.get("headshot")),
        "me": {"weapon": gun, "health": 100, "armor": 0, "helmet": False, "pos": c["me"]["pos"], "ang": c["me"]["ang"]},
        "mate": {"weapon": gun, "health": 100, "armor": 0, "helmet": False, "pos": c["mate"]["pos"],
                 "ang": c["mate"]["ang"]},
        "killer": {"weapon": classname(c["killer"].get("weapon")) or FALLBACK_GUN, "health": 100, "armor": 100,
                   "helmet": True, "pos": c["killer"]["pos"], "ang": c["killer"]["ang"]},
        "killer_dist": c.get("killer_dist"),
    }


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots: newest match first, then the ones he let go or died in first; only the ones
    with sight (seen_s), none from a report older than it."""
    out: dict[str, list[tuple[int, int, dict]]] = {}
    for age, m in enumerate(reversed(matches)):
        for c in (c for c in m.get("trade_chances") or [] if c.get("seen_s") is not None):
            out.setdefault(m.get("map") or "?", []).append((ORDER.get(c.get("outcome"), 4), age, spot(c)))
    return {mp: [s for _, _, s in sorted(ss, key=lambda x: x[:2])][:MAX_SPOTS] for mp, ss in out.items()}


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"trades_{mp}.json"


def client_cfg() -> str:
    return keys_cfg("trade", "tradedrill", "trade", "this trade again")


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/trades/trades_<map>.json for every map with trade chances, and the client binds cfg."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` with trade spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, wins_needed: int = WINS_NEEDED, folder: Path = OUT, start_spot: int = 0) -> dict:
    """The drill's part of the plugin's session.json (coach.serverdrills.write_session); each spot with his gun's
    limit, near to far in bands (coach.tradeband). `start_spot`: 1-based, a crash resumed (coach.history.resume):
    the plugin starts there with its band open, as peeks do (ae29201); the banded order is the same each time."""
    ss = [s | {"limit": limit(s["me"]["weapon"])} for s in tradeband.banded(json.loads(spot_file(mp, folder).read_text()))]
    out = {"wins_needed": wins_needed, "trade_s": TRADE_S, "spots": ss, "bands": list(tradeband.LABELS),
           "lap_wins": tradelap.LAP_WINS, "lap_pct": tradelap.WEAK_PCT}
    return out | ({"start_spot": start_spot} if start_spot else {})


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Traded % of the full-speed reps (inside the drill windows, if given), held under the gate while a spot
    is under its floor (coach.tradefloor), the median seconds to such a trade; the slow stage's trades and
    reps apart (coach.tradestage), "no_ladder" if no rep had a stage."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "result" in r and inside(r)]
    void, reps = tradevoid.voided(reps), tradevoid.counted(reps)
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    top = tradestage.full(reps)
    slow = [r for r in reps if tradestage.stage(r) < tradestage.TOP]
    traded = [r for r in top if r.get("traded")]
    late = [r for r in rs if r.get("event") == "late_kill" and inside(r)]
    enough = len(top) >= MIN_REPS or bool(end)
    pct = round(100 * len(traded) / len(top), 1) if top and enough else None
    return {
        "reps": len(reps), "traded": len(traded), "full_reps": len(top),
        "slow_reps": len(slow), "slow_traded": sum(bool(r.get("traded")) for r in slow),
        "traded_pct": pct,
        "results": dict(Counter(r["result"] for r in reps)),
        "secs": median([r["secs"] for r in traded if isinstance(r.get("secs"), (int, float))]),
        "saw_s": median([r["saw_s"] for r in reps if isinstance(r.get("saw_s"), (int, float))]),
        "late_kills": len(late), "knifed": tradeknife.knifed(reps), "laps": tradelap.score(reps), "void": void,
        "no_ladder": tradestage.no_ladder(reps),
        "cleared": end.get("cleared"), "spots": end.get("spots"),
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
        "spot_sight": tradeswing.sight(reps),
    } | tradestop.stop_score(reps) | tradefollow.follow_score(reps) | tradefloor.gate(pct, top)  # the per-spot floor


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def in_view(s: dict, dist: float = TEST_KILLER_U) -> dict:
    """The spot with its killer `dist` ahead of where he looks, his back to him, at 1 HP: a bot
    playing him stands still and never swings, and his real killers stood 650+ units off,
    behind walls (de_dust2, 2026-12-17: every rep timed out)."""
    (x, y, z), yaw = s["me"]["pos"], s["me"]["ang"][1]
    pos = [round(x + dist * math.cos(math.radians(yaw)), 1), round(y + dist * math.sin(math.radians(yaw)), 1), z]
    return s | {"killer": s["killer"] | {"health": 1, "armor": 0, "helmet": False, "pos": pos, "ang": [0.0, yaw]}}


def test_stage(tmp: Path, n: int) -> dict:
    """`n` spots of TEST_MAP, the killer nearest first, put in view (in_view), one band each (coach.tradeband), one
    trade a spot; the first carries the map's real spots as probes (coach.tradeswing)."""
    real = json.loads(spot_file(TEST_MAP).read_text())
    ss = sorted(real, key=lambda s: s.get("killer_dist") or 1e9)[:n]
    ss = tradeband.test_spots([in_view(s) for s in ss])
    ss[:1] = [s | {"probes": tradeswing.probes(real)} for s in ss[:1]]
    (tmp / "trades").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "trades").write_text(json.dumps(ss))
    return {"folder": tmp / "trades", "wins_needed": 1}


TEST_FIELDS = ("spot", "lap", "label", "result", "run", "stage", "hint", "saw_s", "secs", "cue_s", "my_hits", "killer_placed", "knifed", "ready_s", "stop", "speed", "killer_armor", "band", "killer_died_by", "followup_s", "los_from_start", "swing_u", "event", "late_s")
BLOCK = 3                      # tries of a spot in a row (Model.cs Progress.Block)
REPEATED = "a missed spot came again at once, its run one more, up to 3 tries"
LATE = "a kill just after a miss was logged late_kill, 0 < late_s <= 2"
BUILD = "its ready row named the build of these sources (coach.pluginbuild)"
ARMOR = "every rep logged the killer's armor and helmet as the spot gave them (the self-test's: none, in_view)"


def blocks(rs: list[dict]) -> bool:
    """Progress.Next's rule replayed on the reps: after a miss short of BLOCK tries in a row the next rep is the
    same spot, its run one more; else its run is 1. One repeat must be seen (TradeDrill.Test.cs stages a miss)."""
    prev: dict | None = None
    run, ok, seen = 0, True, False
    for r in rs:
        again = prev is not None and not prev.get("traded") and run < BLOCK
        run = run + 1 if again else 1
        ok &= (not again or r.get("spot") == prev["spot"]) and r.get("run") == run  # type: ignore[index]
        seen |= again
        prev = r
    return seen and ok


def test_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """Every row of the self-test (serverdrills SelfTest rows=True): its reps (the counted ones; its void one apart,
    coach.tradevoid) and its late_kill rows."""
    rs = tradevoid.counted([r for r in rows if "result" in r])
    judged = ("traded", "lost", "missed_unseen", "missed_noshot", "missed_late", "knifed", tradestop.TRADED_MOVING, tradefollow.LOST_HIT)
    return [("every rep was judged", bool(rs) and all(r["result"] in judged for r in rs)),
            ("a rep was traded (the killer died to me)", any(r["result"] == "traded" for r in rs)),
            ("a trade logged when I first saw and shot the killer, and my damage",
             any(r["result"] == "traded" and isinstance(r.get("saw_s"), (int, float))
                 and isinstance(r.get("first_shot_s"), (int, float)) and r.get("dmg_dealt", 0) > 0
                 and r.get("killer_hp_end") is None for r in rs)),
            ("the killer stood where he was on the cue", bool(rs) and all(r.get("killer_placed") for r in rs)),
            ("the mate died to the killer's gun, no suicide in the killfeed",
             bool(rs) and all(r.get("mate_feed") == str(r.get("killer_weapon")).removeprefix("weapon_") for r in rs)),
            ("the cue came 1-2.5 s into the rep", bool(rs) and all(0.9 <= r.get("cue_s", 0) <= 2.6 for r in rs)),
            (REPEATED, blocks(rs)), (tradehint.CHECK, tradehint.hint_ok(rs)),
            (tradestage.CHECK, tradestage.ladder_ok(rs)), (tradeknife.CHECK, tradeknife.knife_ok(rs)),
            (ARMOR, bool(rs) and all(r.get("killer_armor") == 0 and r.get("killer_helmet") is False for r in rs)),
            (tradeband.CHECK, tradeband.bands_ok(rs)), (tradeready.CHECK, tradeready.ready_ok(rs)),
            (LATE, any(r.get("event") == "late_kill" and 0 < r.get("late_s", 0) <= 2 for r in rows)), *tradestop.checks(rs),
            *tradelap.checks(tradevoid.counted(rows)), (BUILD, pluginbuild.current("TradeDrill", rows)),
            (tradevoid.CHECK, tradevoid.void_ok(rows)), *tradefollow.checks(rs), *tradeswing.checks(rows)]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
