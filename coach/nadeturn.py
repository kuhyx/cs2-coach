"""A flash that blinds him is scored at any stage (review 1797769308: Jungle blinded him 4.8 s on 3
throws and was never tagged: coach.nadeselfflash tags learn throws only, and Jungle was never
thrown at learn).

The NadeDrill plugin (Turn.cs): a flashbang lineup with THROWS or more landed throws over TAG_S of
"self_blind_s" on this map, any session and stage (results.jsonl; a self-test's staged rows and
its own), plus this session's rows, is tagged: at its release the one sentence is "TURN AWAY" and
the camera waits TURN_S while his eye yaw is read; more than AWAY_DEG from the release yaw is a
turn. Without it a landing at blind or test does not complete the two in a row, so the lineup
passes only with the turn (and a weak one heals only so, coach.nadeweak). The row: "turn_away"
(tagged), "turned_deg" (the most his yaw moved in TURN_S, null: untagged), "turned". The
self-test's bot turns 180° on every other throw of the staged copy (coach.nadeselfflash.SELF).
"""
from __future__ import annotations

from coach import nadeselfflash

TAG_S, THROWS = 2.0, 2       # Turn.cs TagS, TagThrows
TURN_S, AWAY_DEG = 0.4, 90   # Turn.cs TurnS, AwayDeg
BLIND_S = 4.8                # the staged rows' self_blind_s (review 1797769308's Jungle)


def staged(mp: str, label: str) -> list[dict]:
    """THROWS earlier landed throws of `label` on `mp` that blinded him: taught.jsonl rows that tag it."""
    return [{"label": label, "map": mp, "nade": "flashbang", "landed": True, "self_blind_s": BLIND_S}] * THROWS


def blinds(r: dict) -> bool:
    """A row that counts toward the tag."""
    b = r.get("self_blind_s")
    return r.get("nade") == "flashbang" and r.get("landed") is True and isinstance(b, (int, float)) and b > TAG_S


def tagged(reps: list[dict], staged_n: dict[str, int] | None = None) -> list[bool]:
    """Each of `reps` with "turn_away": tagged by `staged_n` (label: staged rows) and the rows before it."""
    seen = dict(staged_n or {})
    out = []
    for r in reps:
        if "turn_away" in r:
            out.append(seen.get(str(r.get("label")), 0) >= THROWS)
        if blinds(r):
            seen[str(r.get("label"))] = seen.get(str(r.get("label")), 0) + 1
    return out


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's rows: the staged copy is tagged, his turn read on each of its throws, both
    ways; a tagged throw without the turn passes nothing; the tag as the rows count it."""
    rows = [r for r in reps if "turn_away" in r]
    own = [r for r in rows if str(r.get("label")).endswith(nadeselfflash.SELF)]
    turned = [r.get("turned") for r in own]
    staged_n = {str(r.get("label")): THROWS for r in own}
    return [("a flash that blinded him over 2 s on 2 landed throws says TURN AWAY at the release: the row has "
             "turn_away, turned_deg and turned (over 90°), and it passes only once he turned",
             bool(own) and all(r.get("turn_away") is True for r in own) and True in turned and False in turned
             and all((r.get("turned") is True) == (isinstance(r.get("turned_deg"), (int, float)) and r["turned_deg"] > AWAY_DEG)
                     if r.get("turn_away") else r.get("turned") is None and r.get("turned_deg") is None for r in rows)
             and not any(r.get("passed") and r.get("turn_away") and not r.get("turned") for r in rows)
             and [r.get("turn_away") is True for r in rows] == tagged(reps, staged_n))]
