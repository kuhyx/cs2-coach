"""Rule deathmatch: one rifle per side (review 1797840757: the session locked to the AK, so all
142 M4A1-S kills were dropped and maps 2, 4, 6 and 8 scored 0; his side decides the rifle, the
USP maps went to the M4A1-S and the Glock maps to the AK).

Valve's DM keeps him on one side a map. Each map window (coach.dmmaps.split) gets its side:
GSI's player "team" ("T"/"CT", session_math.gsi_sample) in most of his posts, else the side of
the pistols in his hands (a Glock is T, a USP or P2000 CT), else of any side's gun he held. On
a side, its rifle and its pistols count, both toward the session score:

  rifle    the first of his rifles for that side (dm.json's guns that are no pistol) he killed
           with in the session, else the first of them in his guns; none of his guns on that
           side: DEFAULT's (AK on T, M4A1-S on CT)
  pistols  his pistols of that side or of none (a Deagle), plus START's for that side when he
           has none of its own (the Glock on T)

A map with no side known counts as before this module: coach.dmgun.pick over the session.
Kills with a gun that counts on the other side only, an AK on a CT map, are moved to
"<gun> on <side>" (rules["lost"] by that name: "ak47 on CT 3"); other guns keep their names.
rules["sides"] = {side: rifle} of the sides he played, rules["side"] the last map's side, and
rules["gun"] that side's rifle, so the spawn warning (coach.dmoffgun) names only the rifle for
his side now. Each map in rules["maps"] gets its "side" and "gun", so coach.dmgun.per_gun
compares his sessions per rifle by their maps.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from coach import dmgun, dmmaps
from coach.dmopen import gun_kills

SIDES = {"T": {"glock", "tec9", "ak47", "galilar", "sg556", "mac10", "g3sg1"},
         "CT": {"usp_silencer", "hkp2000", "fiveseven", "m4a1", "m4a1_silencer", "famas", "aug", "mp9", "scar20"}}
OF = {f"weapon_{w}": s for s, ws in SIDES.items() for w in ws}
DEFAULT = {"T": "weapon_ak47", "CT": "weapon_m4a1_silencer"}
START = {"T": ["weapon_glock"], "CT": ["weapon_usp_silencer", "weapon_hkp2000"]}
Win = tuple[float, float]


def side(samples: list[dict]) -> str | None:
    """A map's side from his posts in it (the module doc); None when nothing tells."""
    mine = [s for s in samples if s.get("me")]
    for c in (Counter(s.get("team") for s in mine if s.get("team") in SIDES),
              Counter(OF[g] for s in mine if (g := s.get("gun")) in OF and g in dmgun.PISTOLS),
              Counter(OF[g] for s in mine if (g := s.get("gun")) in OF)):
        if c:
            return c.most_common(1)[0][0]
    return None


def guns_of(sd: str, guns: list[str], by: dict) -> tuple[str, set[str]]:
    """(the side's rifle, the guns that count on it) (the module doc; `by`: gun_kills, in kill order)."""
    rifles = [g for g in guns if OF.get(g) == sd and g not in dmgun.PISTOLS] or [DEFAULT[sd]]
    rifle = next((g for g in by if g in rifles), rifles[0])
    pistols = [g for g in guns if g in dmgun.PISTOLS and OF.get(g) in (sd, None)]
    return rifle, {rifle, *pistols, *([] if any(OF.get(g) == sd for g in pistols) else START[sd])}


@dataclass
class Plan:
    """The session's split by side: its kills (by, renamed), the guns that count on some map
    (mine), the sides' rifles, the last map's side, the rifle of a session with no side known
    (old, dmgun.pick) and each map window's (start, end, side, guns that count)."""
    by: dict
    mine: set[str] = field(default_factory=set)
    sides: dict[str, str] = field(default_factory=dict)
    side: str | None = None
    old: str | None = None
    maps: list[tuple[float, float, str | None, set[str]]] = field(default_factory=list)

    @property
    def gun(self) -> str | None:
        """rules["gun"]: the rifle of his side now; no side known: the session's (dmgun.pick)."""
        return self.sides[self.side] if self.side else self.old

    def relabel(self, by: dict, w: Win) -> dict:
        """A map's gun_kills with the guns that count only on the other side renamed."""
        sd, ok = next((s, m) for lo, _, s, m in self.maps if lo == w[0])
        return {(g if sd is None or g in ok or g not in self.mine else f"{g} on {sd}"): c for g, c in by.items()}

    def mark(self, maps: list[dict]) -> None:
        """Each map's "side" and "gun" (its rifle), in rules["maps"]."""
        for m, (*_, sd, _) in zip(maps, self.maps):
            m["side"], m["gun"] = sd, self.sides.get(sd or "")


def plan(a: dict, samples: list[dict], shots: list[tuple[float, str]], clicks: list[tuple[float, str, str]],
         wins: list[Win], guns: list[str]) -> Plan:
    """The session's Plan from GSI, his first shots and clicks, the on-map windows and his guns."""
    by = gun_kills(a, samples, shots, clicks)
    p = Plan({g: [c[0], c[1], dict(c[2])] for g, c in by.items()})
    p.old, old = dmgun.pick(by, guns)
    off = []
    for mw in dmmaps.split(samples, wins):
        lo, hi = mw[0][0], mw[-1][1]
        ss = [s for s in samples if lo <= s["t"] <= hi]
        if (sd := side(ss)) is None:
            p.maps.append((lo, hi, None, old))
            p.mine |= old
            continue
        p.sides[sd], ok = guns_of(sd, guns, by)
        p.maps.append((lo, hi, sd, ok))
        p.mine |= ok
        p.side = sd
        off.append((sd, ok, gun_kills(a, ss, [x for x in shots if lo <= x[0] <= hi], [x for x in clicks if lo <= x[0] <= hi])))
    for sd, ok, mb in off:  # an AK kill on a CT map: "weapon_ak47 on CT"
        for g, c in mb.items():
            if g in p.mine and g not in ok:
                _move(p.by, g, f"{g} on {sd}", c)
    p.mine = p.mine or old  # no map window yet: the session's
    return p


def _move(by: dict, g: str, to: str, c: list) -> None:
    """Moves a map's kills `c` of gun `g` in the session's `by` to the name `to`."""
    src, dst = by.setdefault(g, [0, 0, {}]), by.setdefault(to, [0, 0, {}])
    for i in (0, 1):
        n = min(c[i], src[i])
        src[i], dst[i] = src[i] - n, dst[i] + n
    for how, n in c[2].items():
        n = min(n, src[2].get(how, 0))
        src[2][how] = src[2].get(how, 0) - n
        dst[2][how] = dst[2].get(how, 0) + n
    if not src[0]:
        del by[g]


def label(rules: dict) -> str:
    """The review line's gun part: ", guns ak47 (T) / m4a1_silencer (CT)", else ", gun <the session's>"."""
    if sides := rules.get("sides"):
        return ", guns " + " / ".join(f"{g.removeprefix('weapon_')} ({s})" for s, g in sides.items())
    return f", gun {g.removeprefix('weapon_')}" if (g := rules.get("gun")) else ""
