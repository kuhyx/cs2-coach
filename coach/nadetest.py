"""The lineups drill's headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py):
the spots it stages and its checks on the plugin's rows."""
from __future__ import annotations

import json
import math
from pathlib import Path

from coach import nadedrill
from coach.xhairreplay import TEST_MAP, test_spots


def _replayable(s: dict) -> tuple:
    """Spots the plugin's throw reproduces first: a standing throw (a running one moves on
    for the ~0.2 s between weapon_fire and the release, unrecorded; a book lineup's "move" says
    it), then a jumpthrow or a right or both-button one (the plugin throws CS:GO's full-strength
    formula, a jump JUMP_VZ up); his habits before the book (that formula is not CS2's: a book
    lineup's target is cs2util's real burst, 94 and 151 units from the formula's on Dust2,
    e2e 2026-12-18; a habit's target is near his own throw's), the fewest throws first, then smokes."""
    moving = math.hypot(*(s.get("vel") or [0.0, 0.0])[:2]) > nadedrill.MOVING or s.get("move", "standing") not in nadedrill.BASIC
    return moving, s.get("how") == "jumpthrow" or s.get("click", "left") != "left", s.get("source") == "book", s["count"], \
        s["nade"] != "smokegrenade"


LEARN, NEVER = " (learn)", " (never landed)"   # the staged copies' labels end so


def test_stage(tmp: Path, n: int) -> dict:
    """`n` demo spots of TEST_MAP (_replayable first) into tmp/nades/; three tries a spot, one
    lap, stuck after 3 s. The plugin throws for the bot; every other spot it throws nothing first
    (stuck: the next try gets the marks), then 20 degrees off, then exact, so a landed, a missed
    and a stuck throw show. With `n` even a copy of the first comes next at stage "learn": its first
    visit on the exact angles, not counted (its stuck clock would only put it back on the spot).
    Last another copy at "aim" that taught.jsonl (staged rows from an earlier session: each other
    spot landed, it only missed or landed on another map) has never landed: the plugin's
    Taught.Check must put it back to "learn" when the session loads."""
    ss = sorted((s for s in test_spots(nadedrill.spot_file(TEST_MAP), nadedrill.spots) if s.get("pos")), key=_replayable)[:n]
    learn = [{**ss[0], "label": ss[0]["label"] + LEARN, "stage": "learn"}] if ss and n % 2 == 0 else []
    never = [{**ss[0], "label": ss[0]["label"] + NEVER, "stage": "aim"}] if ss else []
    (tmp / "nades").mkdir(exist_ok=True)
    nadedrill.spot_file(TEST_MAP, tmp / "nades").write_text(json.dumps(ss + learn + never))
    old = {"map": TEST_MAP, "session": "e2e-earlier"}
    rows = [old | {"label": s["label"], "landed": True} for s in ss + learn] \
        + [old | {"label": s["label"], "landed": False} for s in never] \
        + [old | {"map": "de_other", "label": s["label"], "landed": True} for s in never]
    taught = tmp / "nades" / "taught.jsonl"
    taught.write_text("".join(json.dumps(r) + "\n" for r in rows) + "{\n[1]\n")
    return {"folder": tmp / "nades", "laps": 1, "tries": 3, "every": True, "stuck": 3.0, "taught": str(taught)}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    rows = [r for r in reps if "landed" in r]
    throws = [r for r in rows if r.get("how") != "stuck"]
    helped = [b for a, b in zip(rows, rows[1:]) if a.get("how") == "stuck" and b.get("spot") == a.get("spot")]
    return [("a first throw landed on the target", any(r.get("first") and r["landed"] for r in throws)),
            ("a throw missed", any(not r["landed"] for r in throws)),
            ("every throw's burst was found", bool(throws) and all(r.get("land") for r in throws)),
            ("a stuck spot (no throw) was a missed first throw, the next try had the marks",
             any(r.get("first") and not r["landed"] for r in rows if r.get("how") == "stuck")
             and bool(helped) and all(r.get("view") == "hints" for r in helped)),
            ("a learn-stage lineup's first throw was on the exact angles and did not count",
             bool(rows) and all(r.get("first") and r.get("shown") and r.get("view") == "learn"
                 for r in rows if r.get("stage") == "learn" and r.get("first"))),
            ("a lineup staged at aim he never landed was at learn on load (Taught.Check), the ones he landed stayed",
             any(str(r.get("label")).endswith(NEVER) for r in rows)
             and all((r.get("stage") == "learn") == str(r.get("label")).endswith((NEVER, LEARN)) for r in rows))]
