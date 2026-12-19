"""No grenade in the fight, an HE or a molly at the bot (plugins/PeekReplay/PeekReplay.NadeFight.cs), [1797709033579-0].

Round reviews of rounds 5, 9, 18, 19, 20: grenades he never threw; round 20: he peeked with the HE in his hand.
Builds on coach.peeknadeuse (idea 1797709033577-0's nade spots: an HE he died holding makes one too now). Seen by
the bot with a grenade in his hand is PEEKED, a loss. An HE or a molly bursting within NEAR_BOT_U of the bot, before
the bot saw him and before his first shot, is a useful throw. Every row logs "burst_dist" (his nearest HE or fire
burst to the bot, u; null: none). The self-test stages one rep that counts him as holding a grenade ("test_fight").
"""
from __future__ import annotations

PEEKED = "peeked_with_nade"
NEAR_BOT_U = 300.0  # NadeFight.cs NearBotU
LOGGED = "every rep logs burst_dist, his nearest HE or fire burst to the bot (null: none)"
RULE = f"a {PEEKED} rep was not counted; a useful HE burst within {NEAR_BOT_U:.0f} u of the bot"
STAGED = f"the staged rep holding a grenade when the bot saw him ended {PEEKED}"


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0


def _ruled(r: dict) -> bool:
    if r.get("result") == PEEKED:
        return r.get("counted") is False
    if r.get("nade_kind") == "hegrenade" and r.get("nade_useful") is True:
        return _num(r.get("burst_dist")) and r["burst_dist"] <= NEAR_BOT_U
    return True


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    taken = [r for r in reps if "nade_spot" in r]
    return [(LOGGED, bool(taken) and all("burst_dist" in r and (r["burst_dist"] is None or _num(r["burst_dist"])) for r in taken)),
            (RULE, bool(taken) and all(_ruled(r) for r in taken)),
            (STAGED, any(r.get("test_fight") is True and r.get("result") == PEEKED for r in reps))]
