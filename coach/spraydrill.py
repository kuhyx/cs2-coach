"""Spray drill on our own server, at kuhy's own duel distances, with his own guns.

Each lost duel with a demo trace gives a spot: where he stood when the killer opened
fire, facing where the killer stood, so the bot is as far away as the real fight was.
His gun from that duel, if it sprays (rifles, SMGs, machine guns); else the rifle he
used most. The SprayDrill plugin keeps the bot still and alive (health refilled), and
counts every spray exactly: the first SPRAY_BULLETS bullets he fired and how many of
them hit the head or torso. SPRAYS_PER_SPOT sprays, then the next spot.

Plugin rows in csgo/spraydrill/results.jsonl:

    {"t", "session", "map", "spot", "label", "dist", "weapon", "bullets", "hits", "hits_of_10"}
    {"t", "session", "map", "event": "complete|timeup", "sprays", "spots"}

score() gives hits_of_10 like coach.gamelog.spray_hits: the median over sprays of at
least SPRAY_MIN_BULLETS bullets, hits scaled to 10 bullets, once SPRAY_MIN_COUNT are in.

    python -m coach.spraydrill          # write data/spray/spray_<map>.json
"""
from __future__ import annotations

import json
import statistics
from collections import Counter
from pathlib import Path

from coach import setups, strafedrill
from coach.gamelog import SPRAY_BULLETS, SPRAY_MIN_BULLETS, SPRAY_MIN_COUNT
from coach.paths import ROOT
from coach.peekreplay import keys_cfg
from coach.xhairreplay import TEST_MAP, test_spots

OUT = ROOT / "data" / "spray"
CLIENT_CFG = "cs2coach_spray"
SPRAYS_PER_SPOT = 3
FALLBACK = "weapon_ak47"
SPRAY_GUNS = {
    "ak47", "m4a1", "m4a1_silencer", "galilar", "famas", "sg556", "aug", "mp9", "mac10", "mp7",
    "mp5sd", "ump45", "p90", "bizon", "m249", "negev",
}


def sprays(weapon: str) -> bool:
    return weapon.removeprefix("weapon_") in SPRAY_GUNS


def spots(matches: list[dict]) -> dict[str, list[dict]]:
    """map -> spots (strafedrill geometry: at contact, facing him), nearest first; a gun that
    does not spray becomes the spray gun he used most in these duels."""
    out: dict[str, list[dict]] = {}
    for mp, ss in strafedrill.spots(matches).items():
        guns = Counter(s["me"]["weapon"] for s in ss if sprays(s["me"]["weapon"]))
        main = guns.most_common(1)[0][0] if guns else FALLBACK
        out[mp] = [{k: s[k] for k in ("map", "round", "label", "me", "killer", "dist")}
                   | {"weapon": s["me"]["weapon"] if sprays(s["me"]["weapon"]) else main} for s in ss]
    return out


def spot_file(mp: str, folder: Path = OUT) -> Path:
    return folder / f"spray_{mp}.json"


def write(matches: list[dict] | None = None, out: Path = OUT) -> list[Path]:
    """data/spray/spray_<map>.json for every map with traced lost duels."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for mp, ss in spots(setups.load_matches() if matches is None else matches).items():
        f = spot_file(mp, out)
        f.write_text(json.dumps(ss, separators=(",", ":")))
        written.append(f)
    (out / f"{CLIENT_CFG}.cfg").write_text(client_cfg())
    return written


def client_cfg() -> str:
    return keys_cfg("spray", "spraydrill", "spray", "back on the spot")


def maps(candidates: list[str], folder: Path = OUT) -> list[str]:
    """Those of `candidates` that have spots."""
    return [m for m in candidates if spot_file(m, folder).exists()]


def session(mp: str, folder: Path = OUT, laps: int = 0, per_spot: int = SPRAYS_PER_SPOT) -> dict:
    """The drill part of the plugin's session.json for map `mp`."""
    return {"laps": laps, "per_spot": per_spot, "bullets": SPRAY_BULLETS, "min_bullets": SPRAY_MIN_BULLETS,
            "spots": json.loads(spot_file(mp, folder).read_text())}


def score(rs: list[dict], wins: list[tuple[float, float]] | None = None, slack: float = 5.0) -> dict:
    """Median hits of 10 over the full sprays (and the same per gun)."""
    def inside(r: dict) -> bool:
        return wins is None or any(a - slack <= r.get("t", 0) <= b + slack for a, b in wins)
    reps = [r for r in rs if "hits_of_10" in r and inside(r) and r.get("bullets", 0) >= SPRAY_MIN_BULLETS]
    ends = [r for r in rs if r.get("event") in ("complete", "timeup")]
    end = ends[-1] if ends else {}
    per = [r["hits_of_10"] for r in reps]
    by_gun: dict[str, list[int]] = {}
    for r in reps:
        by_gun.setdefault(r.get("weapon") or "?", []).append(r["hits_of_10"])
    return {
        "sprays": len(per),
        "hits_of_10": statistics.median(per) if per and (len(per) >= SPRAY_MIN_COUNT or end) else None,
        "per_gun": {g: statistics.median(v) for g, v in by_gun.items()}, "per_spray": per[-20:],
        "complete": end.get("event") == "complete", "ended": end.get("event"), "ended_t": end.get("t"),
    }


# ---- the headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py)

def test_stage(tmp: Path, n: int) -> dict:
    """The `n` nearest spots of TEST_MAP (a bot sprays close up) into tmp/spray/; one spray a
    spot, one lap, so the session completes."""
    ss = sorted(test_spots(spot_file(TEST_MAP), spots), key=lambda s: s["dist"])[:n]
    (tmp / "spray").mkdir(exist_ok=True)
    spot_file(TEST_MAP, tmp / "spray").write_text(json.dumps(ss))
    return {"folder": tmp / "spray", "laps": 1, "per_spot": 1}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    full = [r for r in reps if r.get("bullets", 0) >= SPRAY_MIN_BULLETS]
    return [("a full spray was counted, bullet by bullet", bool(full)),
            ("its hits on the head or torso were counted", any(r.get("hits", 0) > 0 for r in full))]


def main() -> None:
    for f in write():
        print(f)


if __name__ == "__main__":
    main()
