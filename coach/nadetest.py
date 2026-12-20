"""The lineups drill's headless self-test (coach.serverdrills.SelfTest, tools/peekserver/e2e.py):
the spots it stages and its checks on the plugin's rows."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from coach import nadeaim, nadebias, nadebounce, nadecomeback, nadedrill, nadehelp, nadeidle, nadelearnvoid, naderecall, naderetest, nadeselfflash, nadesets, nadespare, nadevz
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


TRIES = 20   # nadedrill.session()'s: a ceiling, the ladder moves a spot on
THROW_S, BOARD_S, RESTART_S = 1.0, 0.5, 10.0   # the plugin's TestThrowS, TestBoardS, RestartS (NadeDrill.Stuck.cs)
DRIFT = 2.0   # the plugin's TestDriftDeg (Drift.cs): the bot's view moved down on a throw from the exact angles
LEARN, NEVER, CLIMB = " (learn)", " (never landed)", " (climb)"   # the staged copies' labels end so
SUSPECT = " (suspect)"   # the last spot's label, staged target_suspect (coach.nadesuspect)
WRONG = " (wrong lineup)"   # the third spot's: the first's throw, its own target far off (Sets.cs)
JUMP_MS = 60.0   # the plugin's TestJumpMs (Release.cs): a jumpthrow lineup's release after the jump
THINK_S = 0.75   # the plugin's TestThinkS (Picture.cs): a counted throw sooner is taken back, thrown again
MOVED = " (run one step)"   # a copy of the first staged on the move: the plugin drops it on load (Moving.cs)
ON_MOVE = re.compile(r"\b(hold [WAD]|run|walk)\b")   # nadedrill.how_text()'s moves in a label


def test_stage(tmp: Path, n: int) -> dict:
    """`n` demo spots of TEST_MAP (_replayable first) into tmp/nades/; a real session's tries, one
    lap, stuck after 3 s. The plugin throws for the bot (its first throw paused BOARD_S by the
    scoreboard, its second idle past RESTART_S, no throw, so it starts again); every other spot it throws nothing first
    (stuck: the next try gets the marks), then 20 degrees off, then exact, so a landed, a missed
    and a stuck throw show, and the spot passes up the whole ladder; every fourth always 20
    degrees off: 3 misses in a row at one level move it on. Its third visit of every four (exact)
    also has a smoke of his burst at his feet first (NadeDrill.Own.cs): not the throw's, whose
    flight is read on (a smoke the self-test spawns never bursts, it ends at rest). The second is a copy of the first at "aim", CLIMB: only a habit's exact throw lands (a book lineup's target is cs2util's real burst,
    94 units from the formula's on Dust2, e2e 2026-12-18), and the ladder needs 6 landed in a row;
    it is staged a left-click jumpthrow, which the plugin's bot releases JUMP_MS after its jump with a right click, nadevz.TEST_VZ up against its staged range nadevz.TEST_OK (its why says all three). The third, WRONG, is the first's throw too (exact, its
    first visit's), its own target 2000 u off, in a set with the first, whose target it gets as
    the first's burst this session: its first throw is a "wrong_lineup" on the first.
    With 2+ spots the last is staged target_suspect, SUSPECT.
    With `n` even a copy of the first comes next at stage "learn": its first visit on the exact
    angles, not counted (its stuck clock would only put it back on the spot).
    Last another copy at "aim" that taught.jsonl (staged rows from an earlier session: each other
    spot landed, it only missed or landed on another map) has never landed: the plugin's
    Taught.Check must put it back to "learn" when the session loads. Then a copy thrown on the
    move, MOVED (a stale spot file's, review 1797595598): the plugin drops it on load. Then
    coach.nadehelp's NEAR, its target 2 rings off: a near miss. Last a copy thrown at the floor,
    coach.nadebounce's BOUNCE: every throw of it bounces back (Bounce.cs). Then coach.nadeselfflash's
    flashes (last: bot throws go by visit).
    taught.jsonl also has 3 earlier small blind misses, all low, and a big one of the first spot
    (coach.nadebias.staged: Bias.cs's HUD)."""
    book = test_spots(nadedrill.spot_file(TEST_MAP), nadedrill.spots)
    ss = sorted((s for s in book if s.get("pos")), key=_replayable)[:n]
    if len(ss) > 1:   # e2e stages 2
        ss[-1] = {**ss[-1], "label": ss[-1]["label"] + SUSPECT, "target_suspect": True}
    climb = {"label": ss[0]["label"] + CLIMB, "stage": "aim", "how": "jumpthrow", "click": "left", "vz_ok": nadevz.TEST_OK} if ss else {}
    wrong = {**ss[0], "label": ss[0]["label"] + WRONG, "land": [ss[0]["land"][0] + 2000, *ss[0]["land"][1:]],
             "set": {"from": "the test", "call": "TEST COPY",
                     "siblings": [{"label": ss[0]["label"], "call": nadesets.call(ss[0]), "land": None}]},
             "ways": [1, 2], "technique": "standing throws, 1/3 at call"} if ss else {}   # Ways.cs, Technique.cs read them
    ss = ss[:1] + [{**ss[0], **climb}, wrong] + ss[1:] if ss else []
    learn = [{**ss[0], "label": ss[0]["label"] + LEARN, "stage": "learn"}] if ss and n % 2 == 0 else []
    never = [{**ss[0], "label": ss[0]["label"] + NEVER, "stage": "aim"}] if ss else []
    moved = [{**ss[0], "label": ss[0]["label"] + MOVED, "move": "running_one_step"}] if ss else []
    flash = nadeselfflash.stage(book) if ss else []
    bounce = [nadehelp.stage(ss[0]), nadebounce.stage(ss[0])] if ss else []   # NEAR's exact throws miss near
    (tmp / "nades").mkdir(exist_ok=True)
    nadedrill.spot_file(TEST_MAP, tmp / "nades").write_text(json.dumps(naderecall.stage(ss) + learn + never + moved + bounce + flash))
    old = {"map": TEST_MAP, "session": "e2e-earlier"}
    rows = [old | {"label": s["label"], "landed": True} for s in ss + flash + learn + bounce] \
        + [old | {"label": s["label"], "landed": False} for s in never] \
        + [old | {"map": "de_other", "label": s["label"], "landed": True} for s in never] \
        + (nadebias.staged(TEST_MAP, ss[0]["label"]) if ss else [])
    taught = tmp / "nades" / "taught.jsonl"
    taught.write_text("".join(json.dumps(r) + "\n" for r in rows) + "{\n[1]\n")
    return {"folder": tmp / "nades", "laps": 1, "tries": TRIES, "every": True, "stuck": 3.0, "taught": str(taught), "fill_laps": 1}


def test_checks(reps: list[dict]) -> list[tuple[str, bool]]:
    """`reps`: every row (SelfTest rows=True), its reps those with "landed"."""
    rows = [r for r in reps if "landed" in r]
    throws = [r for r in rows if r.get("how") != "stuck"]
    by: dict[str, list[dict]] = {}
    for r in rows:
        if not r.get("retest"):   # a spot's later retest (Retest.cs) is no part of its ladder
            by.setdefault(str(r.get("label")), []).append(r)
    climbed = [rs for rs in by.values() if not rs[0]["landed"] and rs[0].get("level") == "blind"
               and rs[-1].get("passed") and rs[-1].get("level") == "test" and {"hints", "fade"} <= {r.get("level") for r in rs}]
    aimed = {k: [r for r in rs if not r.get("shown")] for k, rs in by.items()}   # a big miss's exact try (Help.cs) moves no level
    skipped = [rs for rs in aimed.values() if 3 <= len(rs) < TRIES and not any(r.get("passed") or r["landed"] for r in rs[-3:])
               and len({r.get("level") for r in rs[-3:]}) == 1 and not any(r.get("passed") for r in rs)]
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
             and all((r.get("stage") == "learn") == str(r.get("label")).endswith((NEVER, LEARN)) for r in rows)),
            ("every throw says its level and whether the spot passed",
             bool(rows) and all(r.get("level") in ("blind", "hints", "fade", "learn", "test", "retest") and "passed" in r for r in rows)),
            ("a spot that missed its blind throw passed after the marks, the marks for 3 s and a blind test", bool(climbed)),
            ("a spot with 3 misses in a row at one level moved on, unpassed", bool(skipped)),
            ("every throw logged its release before its burst, a stuck one none (the review's crosshair frame)",
             bool(throws) and all(isinstance(r.get("release_t"), (int, float)) and 0 < r["t"] - r["release_t"] < 60 for r in throws)
             and all(r.get("release_t") is None for r in rows if r.get("how") == "stuck")),
            ("the scoreboard paused a throw a moment, it went on: paused_s on its row, not in its secs",
             any(BOARD_S / 2 <= (r.get("paused_s") or 0) < RESTART_S
                 and r.get("secs", THROW_S) <= THROW_S + (THINK_S if r.get("rushed") else 0) - BOARD_S / 2
                 for r in throws)),
            ("no input past RESTART_S paused a throw, back it started again: no row for it, paused_s on the next",
             any((r.get("paused_s") or 0) >= RESTART_S and r.get("secs", RESTART_S) < 2 * THROW_S for r in throws)),
            ("a smoke of his bursting at his feet mid-throw was not his throw's: foreign_bursts on its row, its flight read on",
             any((r.get("foreign_bursts") or 0) >= 1 and r.get("how") != "burst" and r.get("land") for r in throws)),
            ("every row says what the clear before it left (leftover_smoke), none left",
             bool(rows) and all(r.get("leftover_smoke") == 0 for r in rows)),
            ("a throw from the exact angles logged his mouse's drift at the release, one he aimed himself none",
             any(r.get("shown") for r in throws)
             and all(r.get("drift") == [DRIFT, 0.0] for r in throws if r.get("shown"))
             and all(r.get("drift") is None for r in rows if r.get("view") not in ("learn", "hints"))),
            *release_checks(throws, rows), *picture_checks(rows), *moving_checks(reps, rows),
            *nadebounce.checks(rows), *nadeselfflash.checks(rows), *nadeidle.checks(reps, BOARD_S, RESTART_S), *nadebias.checks(rows), *nadehelp.checks(rows),
            *naderetest.checks(rows), *nadevz.checks(throws, CLIMB),
            *nadeaim.checks(rows), *naderecall.checks(rows), *nadecomeback.checks(rows), *nadespare.checks(reps),
            *nadelearnvoid.checks(rows)]


def release_checks(throws: list[dict], rows: list[dict]) -> list[tuple[str, bool]]:
    """Release.cs's: the jump's timing and the button against the lineup's; a target_suspect spot;
    Sets.cs's wrong_lineup."""
    climb = [r for r in throws if str(r.get("label")).endswith(CLIMB)]
    sus = [r for r in rows if str(r.get("label")).endswith(SUSPECT)]
    return [("a jumpthrow lineup's throw logged its release after the jump and the button, its miss's why said both",
             bool(climb) and all(r.get("jump_ms") == JUMP_MS and r.get("click") == "right" for r in climb)
             and any(f"released {JUMP_MS:.0f} ms after the jump" in (r.get("why") or "")
                     and "right click, the lineup: left click" in (r.get("why") or "") for r in climb if not r["landed"])
             and any(r.get("jump_ms") is None and r.get("click") is None for r in throws)),
            ("a target_suspect spot's rows said suspect, no other's",
             bool(sus) and all(r.get("suspect") is str(r.get("label")).endswith(SUSPECT) for r in rows)),
            ("a set's missed first throw on a sibling's target was a wrong_lineup naming it, its why \"you threw ...\"",
             any(r.get("result") == "wrong_lineup" and r.get("first") and f"{r.get('wrong_lineup')}{WRONG}" == r["label"]
                 and str(r.get("why")).startswith("you threw ") for r in throws)
             and all(r.get("wrong_lineup") is None for r in rows if r.get("result") != "wrong_lineup"))]


def picture_checks(rows: list[dict]) -> list[tuple[str, bool]]:
    """Picture.cs's: a counted (or retest's, Retest.cs) miss's picture before the next throw, a counted throw too soon taken back."""
    after = [b for a, b in zip(rows, rows[1:])
             if (a.get("first") and not a.get("suspect") or a.get("retest")) and not a.get("shown") and not a["landed"]
             and a.get("help_level") != "fade"]   # a near miss: no picture (coach.nadehelp)
    rushed = [r for r in rows if r.get("rushed")]
    return [("after a counted miss its picture held his view on the exact angles: the next row's pictured, no other's",
             bool(after) and all(isinstance(b.get("pictured"), (int, float)) and b["pictured"] >= 0 for b in after)
             and sum(r.get("pictured") is not None for r in rows) == len(after)),
            ("a counted throw under THINK_S was taken back and thrown again: the counted row lists it, rushed",
             bool(rushed) and all(r.get("first") and not r.get("shown") and r.get("secs", 0) >= THINK_S
                                  and all(x < THINK_S for x in r["rushed"]) for r in rushed))]


def moving_checks(reps: list[dict], rows: list[dict]) -> list[tuple[str, bool]]:
    """Moving.cs's: MOVED, staged on the move, dropped on load with one row saying so."""
    skips = [(r.get("why"), r.get("n")) for r in reps if r.get("event") == "skipped"]
    return [("the lineup on the move was dropped on load: one skipped row (none more on the hot reload), no row of it",
             skips == [("moving lineup", 1)] and bool(rows) and not any(ON_MOVE.search(str(r.get("label"))) for r in rows))]
