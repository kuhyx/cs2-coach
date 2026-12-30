"""Rule deathmatch: his mouse1 holds counted, each count under its own name (review 1797522606:
"158 shots with 142 bursts and 9.9 % (about 14) of them held 0.5 s or more doesn't add up").

It did add up: the evidence's "shots" (coach.practice) are mouse1 presses with any gun, a burst
is a press with a gun that fires while held, and a burst is 1 bullet or many: that session's
key log, read again, has 125 holds of 1 bullet and 14 of 6 or more, about 312 bullets.
So judge() keeps (rules, count()):

  presses      mouse1 presses on the map, any gun (the evidence's "shots")
  dead_presses those of them that start while he is dead (coach.dmdead spans); they are in
               none of the four counts below
  board_clicks presses on the open scoreboard's cursor (coach.dmboard): no shot, in none
               of the other counts
  bursts       those with a gun that fires while held: no pistol but the CZ, no knife,
               grenade, zeus or bomb (a knife swing or a throw is no burst)
  long_bursts  bursts held SPRAY_MS or more: a 6th rifle bullet at 600 rpm, past the burst
  bullets      each burst's hold time x its gun's fire rate (RATE), at most a magazine; a
               semi-auto press is one bullet; bullets >= bursts >= long_bursts always
  holds_ms     each burst's hold, in order
  gsi_ammo     what GSI saw leave his magazine: the drops in the active gun's ammo_clip from
               post to post, his own posts on the map with one gun (posts come at most every
               0.5 s, so a switch or reload right after a burst hides it); None: no post
               carried "ammo" (sessions before it)

The burst check shows its count next to its share (check()), "9.9 (14 of 142 bursts)", so a
one-burst swing is plain, and the review line has the counts (line()).

A click on the death screen fires nothing (review 1798639088: 845 presses, 454 of them while
dead, read as 5.5 % long bursts, 46 of 840, and passed; alive it was over 10 %, with 1395
"bullets" against 391 GSI saw leave his magazine), so only presses that start alive are bursts.
"""
from __future__ import annotations

import bisect
from collections.abc import Sequence
from itertools import pairwise

from coach import dmboard, dmoffgun

SPRAY_MS = 500                # mouse1 held this long: a 6th bullet at 600 rpm (AK, M4), past the burst
SEMI = {f"weapon_{w}" for w in ("glock", "hkp2000", "usp_silencer", "p250", "fiveseven", "tec9", "deagle",
                                "elite", "revolver", "ssg08", "awp", "nova", "mag7", "sawedoff")}  # a hold is one shot
RATE = {f"weapon_{w}": rm for w, rm in {   # rounds per minute, magazine
    "ak47": (600, 30), "m4a1": (666, 30), "m4a1_silencer": (600, 20), "galilar": (666, 35), "famas": (666, 25),
    "aug": (600, 30), "sg556": (545, 30), "mp9": (857, 30), "mac10": (800, 30), "mp7": (750, 30),
    "mp5sd": (750, 30), "ump45": (666, 25), "p90": (857, 50), "bizon": (750, 64), "negev": (800, 150),
    "m249": (750, 100), "cz75a": (600, 12), "xm1014": (240, 7), "g3sg1": (240, 20), "scar20": (240, 20)}.items()}
DEFAULT = (600, 30)           # a gun not known (no GSI post yet): a rifle's


def fires_held(gun: str | None) -> bool:
    """A gun that fires while mouse1 is held (unknown: yes, as a rifle)."""
    return gun is None or gun not in SEMI and (gun in RATE or dmoffgun.primary(gun))


def spray(gun: str | None, hold_ms: int) -> bool:
    """A burst held past the burst: the score's long burst, the strip's "SPRAY" (coach.dmspray)."""
    return fires_held(gun) and hold_ms >= SPRAY_MS


def bullets(gun: str | None, hold_ms: int) -> int:
    """Bullets a hold fires: 1 at the press, then one per cycle, at most a magazine."""
    if gun in SEMI:
        return 1
    rpm, mag = RATE.get(gun or "", DEFAULT)
    return min(mag, 1 + hold_ms * rpm // 60000)


def holds(clicks: list[tuple[float, str, str]], samples: list[dict]) -> list[tuple[str | None, int]]:
    """(gun, ms held: the key log's resolution) of each mouse1 press with its release: the gun
    in his hands at the press (the last GSI post's)."""
    ts, held, gun = [], [], None
    for s in samples:
        gun = s.get("gun") or gun
        ts.append(s["t"])
        held.append(gun)
    out, down = [], None
    for t, kind, code in clicks:
        if code != "1":
            continue
        if kind == "b+":
            down = t
        elif down is not None:
            i = bisect.bisect_right(ts, down)
            out.append((held[i - 1] if i else None, round(1000 * (t - down))))
            down = None
    return out


def count(clicks: list[tuple[float, str, str]], samples: list[dict], wins: list[tuple[float, float]],
          dead: Sequence[tuple[float, float]] = ()) -> dict:
    """The rules' counts (the module doc); `dead`: coach.dmdead.spans."""
    downs = [t for t, k, c in clicks if k == "b+" and c == "1"]
    gone = {t for t in downs if any(lo <= t < hi for lo, hi in dead)}
    hs = holds([c for c in clicks if c[0] not in gone or c[1:] != ("b+", "1")], samples)
    auto = [(g, h) for g, h in hs if fires_held(g)]
    return {"presses": len(downs), "dead_presses": len(gone), "bursts": len(auto),
            "board_clicks": sum(k == "b+" and c == dmboard.CODE for _, k, c in clicks),
            "long_bursts": sum(spray(g, h) for g, h in auto),
            "bullets": sum(bullets(g, h) for g, h in hs if g in SEMI or fires_held(g)),
            "holds_ms": [h for _, h in auto], "gsi_ammo": gsi_ammo(samples, wins)}


def gsi_ammo(samples: list[dict], wins: list[tuple[float, float]]) -> int | None:
    """Rounds GSI saw leave his magazine on the map (the module doc); None: no post had "ammo"."""
    on = [s for s in samples if any(lo <= s["t"] <= hi for lo, hi in wins)]
    mine = [s if s.get("me") and isinstance(s.get("ammo"), int) and s.get("gun") else None for s in on]
    if not any(mine):
        return None
    return sum(max(0, p["ammo"] - s["ammo"]) for p, s in pairwise(mine) if p and s and p["gun"] == s["gun"])


def check(c: dict) -> dict:
    """The burst check's count: {"n": long bursts, "of": bursts}, shown next to its %."""
    return {"n": c["long_bursts"], "of": c["bursts"]}


def line(rules: dict) -> str:
    """"; mouse1 158 presses, 142 bursts, about 312 bullets (GSI ammo 290)" for the review
    line; "" with no press or before rules had "bullets"."""
    if not rules.get("presses") or "bullets" not in rules:
        return ""
    gsi = f" (GSI ammo {g})" if (g := rules.get("gsi_ammo")) is not None else ""
    dead = f" ({n} while dead, in no burst)" if (n := rules.get("dead_presses")) else ""
    board = f", {n} more on the open scoreboard (no shot)" if (n := rules.get("board_clicks")) else ""
    return f"; mouse1 {rules['presses']} presses{dead}, {rules['bursts']} bursts, about {rules['bullets']} bullets{gsi}{board}"
