"""The peek drill's duel fields, checked on the self-test's rows (plugins/PeekReplay/PeekReplay.Duel.cs).

Each rep row logs "dmg_dealt" (the damage he dealt the bot), "bot_hp_end" (the bot's HP when the rep
ended) and, in seconds into the rep, "saw_t" (the bot first spotted him), "first_shot_t" (his first
shot) and "bot_first_shot_t" (the bot's first weapon_fire); each time null if it never happened.
Review 1797596495: a head hit that didn't kill and a killer who shot first read the same before
(head_first true, lost). The flash tells them apart: "HEAD HIT, 24 HP left: second bullet faster",
"HE SHOT FIRST by 0.18 s".
"""
from __future__ import annotations

TIMES = ("saw_t", "first_shot_t", "bot_first_shot_t")
SHOT = "the bot's first shot was logged, on every lost rep too"


def _t(v: object) -> bool:
    return v is None or isinstance(v, (int, float)) and v >= 0


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """What the bot e2e's rows must show of the duel fields."""
    wins = [r for r in reps if r.get("won")]
    lost = [r for r in reps if r.get("result") == "lost"]
    return [
        ("every rep logs the damage he dealt, the bot's HP at its end, and when the bot saw him, he shot and "
         "the bot shot (s into the rep; his first shot on every rep with a shot)",
         bool(reps) and all(isinstance(r.get("dmg_dealt"), int) and "bot_hp_end" in r and all(_t(r.get(k, -1)) for k in TIMES)
                            and (r.get("first_shot_t") is not None) is bool(r.get("shots")) for r in reps)),
        ("every won rep left the bot at 0 HP, after damage he dealt",
         bool(wins) and all(r.get("bot_hp_end") == 0 and (r.get("dmg_dealt") or 0) > 0 for r in wins)),
        (SHOT, any(r.get("bot_first_shot_t") is not None for r in reps)
                and all(r.get("bot_first_shot_t") is not None for r in lost)),
        ("a rep logged when the bot first saw him", any(r.get("saw_t") is not None for r in reps)),
    ]
