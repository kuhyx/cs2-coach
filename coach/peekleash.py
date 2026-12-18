"""The peek drill's leash, checked on the self-test's rows (plugins/PeekReplay/PeekReplay.Leash.cs; out of
coach.peektest for its size)."""
from __future__ import annotations

LEASH_SLACK = 16.0             # past the leash before a pull: one tick's step of a running bot is ~4 u


def checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """The killer stays at the duel once it starts (PeekReplay.Leash.cs; kuhy: "the bot keeps on escaping me")."""
    fought = [r for r in reps if r.get("engage")]
    return [("the killer stayed at the duel: every engaged rep logged how far he got, never past the leash",
             bool(fought) and all(isinstance(r.get("bot_off"), (int, float)) and isinstance(r.get("leash_u"), (int, float))
                                  and r["bot_off"] <= r["leash_u"] + LEASH_SLACK for r in fought))]
