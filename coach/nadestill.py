"""A shown throw with a jump or feet off the spot is no learned picture (NadeDrill LearnStill.cs, review
1798457114: on Garden's exact angles he jumped, 158 u/s up, from 58 u off the ring; it passed as his demo
and the first blind throw after it bounced 931 u off).

On a lineup thrown standing or crouched, a shown throw released at over UP_VZ up when the lineup has no
jump, or with his feet over nadestand.RING off the spot, is void and thrown again as coach.nadelearnvoid
says (one count of MAX_VOIDS for every reason). The HUD says what to do, "Stand still, no jump" or "Stay
in the blue ring"; the row's "void_why" is "jump" or "feet" (the jump when both hold), null otherwise.
A jumpthrow lineup is never void for its jump, a run or walk throw for neither: the plugin replays that on
every row ("still_rule_ok"), and the self-test's shown jumpthrows (over UP_VZ up) must go on.

The self-test stages a stage-learn copy, STILL: its first shown throw is jumped and off the spot, its
second and third are off the spot. The third goes on (the count is shared), its blind throws pass.
"""
from __future__ import annotations

from coach.nadestand import RING, off

UP_VZ = 50.0   # the plugin's LearnStill.Vz
STILL = " (still) (learn)"   # LearnStill.Test; it ends as coach.nadetest.LEARN does


def stage(first: dict) -> list[dict]:
    """The staged copy of the first spot, thrown standing with no jump."""
    return [{**first, "label": first["label"] + STILL, "stage": "learn", "how": "throw", "move": "standing"}]


def why(r: dict) -> str | None:
    """The reason a shown throw of a lineup with no jump is void for; None: neither."""
    if (r.get("vz") or 0.0) > UP_VZ:
        return "jump"
    return "feet" if (off(r) or 0.0) > RING else None


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order."""
    mine = [r for r in rows if str(r.get("label")).endswith(STILL)]
    said = [r.get("void_why") for r in mine]
    jumped = [r for r in rows if r.get("shown") and r.get("jump_ms") is not None and (r.get("vz") or 0.0) > UP_VZ]
    return [("a shown throw jumped and off the spot was void for its jump, the two after it for the feet, "
             "the third went on: one count of repeats",
             said[:3] == ["jump", "feet", "feet"] and all(r.get("learn_void") and why(r) == r["void_why"] for r in mine[:3])
             and len(mine) > 3 and not any(r.get("shown") for r in mine[3:])),
            ("no other throw was void for a jump or the feet, no shown one off the spot went on as a learned picture",
             not any(said[3:]) and not any(r.get("void_why") for r in rows if r not in mine)
             and all(r.get("learn_void") for r in rows if r.get("shown") and (off(r) or 0.0) > RING)),
            ("a jumpthrow lineup's shown throws were never void for their jump, and one was thrown",
             bool(jumped) and not any(r.get("void_why") for r in jumped)),
            ("every row replayed the rule right: a jumpthrow never void for its jump, a run or walk throw never "
             "for its feet (still_rule_ok)", bool(rows) and all(r.get("still_rule_ok") is True for r in rows))]
