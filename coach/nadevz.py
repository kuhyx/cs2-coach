"""The jump speed a jumpthrow lineup's throws land with: his own, not the lineup's (review
1797683317: both Dust2 jumpthrows took 280 u/s up as "the lineup's"; his landed throws were at 126
to 213 u/s, so "up 149 u/s, the lineup's 280" was on every miss and never explained one, and it
kept the why from ever being empty, which coach.nadesuspect's target_suspect check needs).

Once MIN or more of his throws of a lineup landed with their release logged (the plugin's "vz",
up at the release, Release.cs), the session's spot carries "vz_ok": [min, max] of them. The
plugin's Release.Parts then names the speed only when his is more than Release.VzTol outside that
range ("up 260 u/s, your landed 126-211"); until then only inside the timing part, when the jump's
timing is off as well. A why made only of the old speed part (the unmeasured "the lineup's"
reference, rows before this) counts as empty for nadesuspect: nothing measured wrong in it. One
against his own range is a measured reason and stays one.

Timing only with the speed off (review 1797862708: a 543 u miss blamed on "released 47 ms before
the jump" at 159 u/s, the same lineup landed 2 u off at 47 ms and 161 u/s): once his range is known,
Release.Parts names the jump's timing only when his speed is outside it too; "jump_ms" is logged
as ever. Self-test: coach.nadeheld's jumpthrow copy is staged with TEST_IN, a range TEST_VZ is
inside, so its late (JUMP_MS) miss blames its aim, never the timing (inside()).

The day's own throws count too (review 1798458821: three misses on A Short From Outside Long blamed on
the jump at 137 to 147 u/s, a lineup learned that day, so without a range, that he had landed at 125 to
186 u/s): the plugin's UpRange.cs widens the plan's range by the session's landed throws from the MIN-th
on, widen(). A row's "vz_ok" is the range its throw was judged by, "vz_fix" the aim fix a miss freed of
the jump showed in its place (None: none), "vz_rule_ok" the plugin's rule replayed. Self-test: session().

A book jumpthrow can be a standing throw (review 1798456040: CT Spawn From Tetris, 10 landings at 0 u/s up,
both jumps over 800 u off): the plugin's StandFix.cs turns a spot standing once STAND_MIN throws of it landed
without a jump this session and none landed with one, standing(); its later rows log "how_fixed": true.
"""
from __future__ import annotations

import re

MIN = 3          # landed throws before his range is the reference
JUMPED = 50.0    # u/s up: a throw under it did not jump (the plugin's "jump" part)
STAND_MIN = 3    # landed without a jump, none with one: a standing throw (the plugin's StandFix.Min)
TOL = 30.0       # the plugin's Release.VzTol: this far outside his range is still normal
SPEED = re.compile(r"up -?\d+ u/s, the lineup's -?\d+")   # the old speed part alone
TEST_VZ = 200.0  # the plugin's TestVz (Release.cs): a self-test jumpthrow's speed up at the release
TEST_OK = [120.0, 150.0]   # the self-test's staged range: TEST_VZ is over VzTol (30) above it
TEST_IN = [TEST_VZ - 10.0, TEST_VZ + 10.0]   # ... and one TEST_VZ is inside (coach.nadeheld's copy)


def jumps(s: dict) -> bool:
    """The plugin's Spot.Jumps."""
    v = s.get("vel") or []
    return s.get("how") == "jumpthrow" or len(v) == 3 and v[2] > 100.0


def ok(label: str, rows: list[dict]) -> list[float] | None:
    """[min, max] of his landed jumped throws' speed up at the release; None with fewer than MIN."""
    vz = [float(r["vz"]) for r in rows if r.get("label") == label and r.get("landed") is True
          and isinstance(r.get("vz"), (int, float)) and r["vz"] >= JUMPED]
    return [min(vz), max(vz)] if len(vz) >= MIN else None


def mark(pick: list[dict], rows: list[dict]) -> list[dict]:
    """A session's spots, each jumpthrow lineup with his range once known ("vz_ok")."""
    out = []
    for s in pick:
        k = ok(s["label"], rows) if jumps(s) else None
        out.append({**s, "vz_ok": k} if k else s)
    return out


def widen(plan: list[float] | None, landed: list[float]) -> list[float] | None:
    """The plugin's UpRange.Of: the plan's range and the session's `landed` speeds up, MIN or more of them."""
    if len(landed) < MIN:
        return plan
    both = [*landed, *(plan or [])]
    return [min(both), max(both)]


def standing(landed_vz: list[float]) -> bool:
    """The plugin's StandFix.Is, on the speeds up of a jumpthrow lineup's landed throws."""
    stood = sum(v < JUMPED for v in landed_vz)
    return stood >= STAND_MIN and stood == len(landed_vz)


def fixed(rows: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: each row's "how_fixed" is standing() of its lineup's earlier landed throws (once
    true it stays), and replays the rule on the Tetris throws."""
    throws = [r for r in rows if "landed" in r and r.get("how") != "stuck"]
    landed: dict[object, list[float]] = {}
    done: set[object] = set()
    right = True
    for r in throws:
        label, got = r.get("label"), r.get("how_fixed")
        right = right and isinstance(got, bool) and (got or label not in done)
        if got:
            done.add(label)
            right = right and standing(landed.get(label, []))
        if r["landed"] and isinstance(r.get("vz"), (int, float)):
            landed.setdefault(label, []).append(r["vz"])
    return [("a jumpthrow lineup turns standing only after enough landed throws without a jump, and every row replays "
             "the rule (review 1798456040)", bool(throws) and right and all(r.get("stand_rule_ok") is True for r in throws))]


def empty(why: object) -> bool:
    """A why nothing measured is wrong in: "" or only the old speed part (None: an old row, unknown)."""
    return isinstance(why, str) and (why == "" or SPEED.fullmatch(why) is not None)


def checks(throws: list[dict], suffix: str) -> list[tuple[str, bool]]:
    """The self-test's: the jumpthrow copy (label ending `suffix`), staged with TEST_OK and thrown
    at TEST_VZ, logs that speed and its late miss names it against his range."""
    lo, hi = TEST_OK
    climb = [r for r in throws if str(r.get("label")).endswith(suffix)]
    part = f"(up {TEST_VZ:.0f} u/s, your landed {lo:.0f}-{hi:.0f})"
    return [("a jumpthrow lineup's speed up is judged against his own landed range: its late miss names it",
             bool(climb) and all(r.get("vz") == TEST_VZ for r in climb)
             and any(part in str(r.get("why")) for r in climb if not r["landed"]))]


def inside(rows: list[dict], suffix: str) -> list[tuple[str, bool]]:
    """The self-test's: the copy (label ending `suffix`) staged with TEST_IN, thrown late at TEST_VZ:
    a miss of it has a why and none names the release's timing."""
    miss = [r for r in rows if str(r.get("label")).endswith(suffix) and r.get("landed") is False and r.get("vz") == TEST_VZ
            and isinstance(r.get("jump_ms"), (int, float)) and abs(r["jump_ms"]) > 20.0]
    return [("a late jumpthrow at a speed inside his landed range: its miss blames something else, never the timing",
             bool(miss) and all(r.get("why") and "ms after the jump" not in r["why"] and "ms before the jump" not in r["why"] for r in miss)),
            *session(rows)]


def session(rows: list[dict]) -> list[tuple[str, bool]]:
    """The self-test's: each jumpthrow lineup (its throws carry a "jump_ms") starts on its staged range, widened
    by its own landed throws from the MIN-th on; a miss inside its range never names the jump."""
    throws = [r for r in rows if "landed" in r and r.get("how") != "stuck"]
    by: dict[object, list[dict]] = {}
    for r in throws:
        by.setdefault(r.get("label"), []).append(r)
    right, wider, blamed = True, 0, 0
    for got in by.values():
        if all(r.get("jump_ms") is None for r in got):
            continue
        plan, landed = got[0].get("vz_ok"), []
        for r in got:
            k = widen(plan, landed)
            right, wider = right and r.get("vz_ok") == k, wider + (k != plan)
            blamed += bool(k and k[0] - TOL <= r["vz"] <= k[1] + TOL and "the jump" in (r.get("why") or ""))
            if r["landed"] and r["vz"] >= JUMPED:
                landed.append(r["vz"])
    return [(f"a jumpthrow lineup's speed range took in this session's landed throws from the {MIN}rd on ({wider} throws judged by a wider "
             "one than staged), and no miss inside its range named the jump", right and wider > 0 and blamed == 0),
            ("every throw's row replays the range on A Short's throws (review 1798458821)",
             bool(throws) and all(r.get("vz_rule_ok") is True for r in throws)),
            *fixed(rows)]
