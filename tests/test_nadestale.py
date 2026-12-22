"""coach.nadestale: old bias lines expire and name their lineup (review 1797758181: "3/3 HIGH" stayed
on the HUD for about 25 laps with no new miss)."""
from __future__ import annotations

from coach import nadebias as B
from coach import nadestale as S

CAR = "CT A Car Bottom Flash(Pistol Round Setup) (stand still, left click)"
LONG = "CT A Long Delay Push Pop Flash From Boost (stand still, left click)"


def throw(label: str, t: float, dp: float | None = None) -> dict:
    landed = dp is None
    return {"map": "de_dust2", "label": label, "view": "blind", "landed": landed, "t": t,
            "dpitch": None if landed else dp, "dyaw": None if landed else 0.0}


HIGH = [throw(CAR, 0, -1.1), throw(LONG, 10, -1.2), throw(CAR, 20, -1.0)]


def test_short_names() -> None:
    assert S.short(CAR) == "A Car Bottom Flash" and S.short("T B Rush (jumpthrow)") == "B Rush"
    assert S.short("(stand still)") == "(stand still)" and S.short(None) == "" and S.short("bias 2") == "bias 2"


def test_the_line_names_its_lineup() -> None:
    assert B.line(HIGH, 30) == "A Car Bottom Flash + 1 more: 3 misses HIGH (avg 1°): check the height anchor"
    one = HIGH + [throw(LONG, 25, 2.0), throw(LONG, 26, 2.0), throw(LONG, 27, 2.0)]   # 3 HIGH, 3 LOW: no share
    assert B.line(one, 30) is None
    assert S.named([HIGH[0]]) == "A Car Bottom Flash: 1 miss" and S.named([HIGH[0], HIGH[2]]) == "A Car Bottom Flash: 2 misses"
    assert S.named([HIGH[1], HIGH[0]]) == "A Car Bottom Flash + 1 more: 2 misses"   # a tie: the newest


def test_eight_clean_in_a_row_drop_it() -> None:
    clean = [throw(LONG, 30 + i) for i in range(S.CLEAN)]
    assert B.line(HIGH + clean[:-1], 60) is not None and B.line(HIGH + clean, 60) is None
    big = throw(LONG, 31, 12.0)                                                 # a big miss breaks the run
    assert B.line(HIGH + clean[:4] + [big] + clean[4:], 60) is not None
    assert B.line(HIGH + clean + [big], 60) is None                             # ...but doesn't bring it back
    assert B.line(HIGH + clean + [throw(CAR, 40, -1.0)], 60) is not None        # a new small miss does


def test_ten_minutes_old_drop_it() -> None:
    assert B.line(HIGH, 20 + S.STALE_S) is not None and B.line(HIGH, 20.1 + S.STALE_S) is None
    assert B.line(HIGH) is not None                                             # no clock: no age
    assert B.line([{**r, "t": None} for r in HIGH], 1e9) is not None            # no "t": the staged ones
    assert S.now(HIGH + ["junk", {"t": "x"}]) == 20 and S.now([]) is None


def test_score_line_at_the_sessions_end() -> None:
    from coach import nadedrill as nd
    rows = [{**r, "stage": "aim"} for r in HIGH]
    assert nd.score(rows)["aim_bias"]["line"] == B.line(HIGH)
    later = rows + [{**throw(LONG, 20 + S.STALE_S + 1), "stage": "aim", "view": "hints"}]
    assert nd.score(later)["aim_bias"]["line"] is None


def test_the_self_test_check_follows_the_rule() -> None:
    first = B.line(B.staged("de_x", "x")[:-1])
    landed = [{"view": "blind", "landed": True, "dpitch": None, "dyaw": None, "t": i, "bias": first, "nade": B.STAGED_NADE} for i in range(S.CLEAN)]
    after = {"view": "blind", "landed": True, "dpitch": None, "dyaw": None, "t": 9, "bias": None, "nade": B.STAGED_NADE}
    assert B.checks(landed + [after])[4][1] is True
    assert B.checks(landed + [{**after, "bias": first}])[4][1] is False         # still shown after 8 clean
