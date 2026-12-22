"""A voided shown throw that lands centred becomes his own picture once he repeats it (NadeDrill
OwnPic.cs, review 1797771266: on Close Mid Corners his voided learn throw, 60°/68° from the book,
landed 9 u off, centred; his blind throws at that same picture then passed: the 3 voids taught him
nothing). Builds on coach.nadelearnvoid without undoing it.

A shown throw void only for its drift (past nadelearnvoid.DRIFT_DEG, no wrong click) that landed
"centred" logs "own_ang" (his release: the angles he was put on + the drift) and says "YOUR OWN
PICTURE landed 9 u: throw it the same way again"; it is still a void. Its repeat, shown, landed and
released within OWN_DEG of own_ang on both axes, logs "own_pic": true and is no void; from then on in
that session the lineup's angles are his ("aim_ref": "own" on its rows, "book" on the others). A
repeat that misses is what nadelearnvoid makes it. The self-test's stage-learn copy (coach.nadetest.LEARN,
its spot STAGE) drifts TEST_DEG down on its exact-angles throws until it is his (TestDriftDeg after).
"""
from __future__ import annotations

OWN_DEG = 3.0       # OwnPic.Deg
TEST_DEG = 6.0      # OwnPic.TestDeg: the staged copy's drift down
LABEL = " (learn)"  # coach.nadetest.LEARN: the staged copy's label ends so
STAGE = {"own_test": True}   # its spot's (Spot.OwnTest)


def staged(r: dict) -> bool:
    """A throw of the staged copy drifted TEST_DEG (before it was his)."""
    return str(r.get("label")).endswith(LABEL) and r.get("drift") == [TEST_DEG, 0.0]


def _near(a: list, b: list) -> bool:
    return abs(a[0] - b[0]) <= OWN_DEG and abs((a[1] - b[1] + 180) % 360 - 180) <= OWN_DEG


def owned(rows: list[dict], label: str) -> bool:
    """`label`'s rows: a centred void with own_ang, then its own_pic repeat (landed, no void, within
    OWN_DEG of it), then every row of it in the own frame."""
    mine = [r for r in rows if r.get("label") == label]
    i = next((k for k, r in enumerate(mine) if r.get("own_pic")), None)
    if i is None or i == 0:
        return False
    cand, pic = mine[i - 1], mine[i]
    return (bool(cand.get("learn_void")) and cand.get("grade") == "centred" and isinstance(cand.get("own_ang"), list)
            and pic.get("learn_void") is False and pic.get("landed") is True and pic.get("aim_ref") == "own"
            and isinstance(pic.get("own_ang"), list) and _near(pic["own_ang"], cand["own_ang"])
            and all(r.get("aim_ref") == "own" for r in mine[i:]))


def lone(rows: list[dict]) -> bool:
    """Every own_pic row has a void with own_ang of its lineup right before it."""
    for i, r in enumerate(rows):
        if r.get("own_pic"):
            prev = next((p for p in reversed(rows[:i]) if p.get("label") == r.get("label")), {})
            if not (prev.get("learn_void") and prev.get("own_ang")):
                return False
    return True


def checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """`rows`: the self-test's throw rows, in order: the staged copy is his, a lineup never his in the book frame."""
    mine = {r.get("label") for r in rows if r.get("own_pic")}
    return [(f"a learn throw void only for its {TEST_DEG:g}° drift that landed centred kept his angles (own_ang); "
             f"its repeat within {OWN_DEG:g}° was his own picture (own_pic, no void), the lineup's rows after it aim_ref own",
             any(str(m).endswith(LABEL) for m in mine) and all(owned(rows, str(m)) for m in mine) and lone(rows)
             and all(r.get("aim_ref") == "book" for r in rows if r.get("label") not in mine))]
