"""coach.nadescore: only first throws of lineups past "learn" test his memory, the gate over the last 5
(review 1797595598: score 1 was 1 of 10 first throws, 9 of them never-seen lineups thrown blind)."""
from __future__ import annotations

from coach import nadedrill as nd
from coach import nadescore


def row(t: int, landed: bool, stage: str | None = "aim", **kw: object) -> dict:
    return {"t": t, "landed": landed, "first": True, "stage": stage, "label": f"L{t}", "dist": 10.0} | kw


def test_the_review_session_scores_its_one_test() -> None:
    rs = [row(1, True)] + [row(t, False, "learn", shown=False) for t in range(2, 11)]
    g = nd.score(rs)
    assert (g["landed_of_5"], g["tests"], g["tests_landed"], g["tried"], g["landed"], g["preview"]) == (1, 1, 1, 10, 1, 9)
    assert g["firsts"] == "tests 1/1, all firsts 1/10"


def test_the_gate_reads_the_last_five_tests() -> None:
    rs = [row(t, t <= 3, "call" if t % 2 else "aim") for t in range(1, 9)]   # lands 1-3, misses 4-8
    rs.insert(4, row(99, True, "learn", shown=True))      # a preview on the exact angles: not a test
    rs.append(row(100, True, suspect=True))                 # a target_suspect spot's: nothing
    rs.append(row(101, True) | {"first": False})            # a retry: no first throw
    g = nd.score(rs)
    assert (g["landed_of_5"], g["tests"], g["tests_landed"], g["preview"]) == (0, 8, 3, 1)
    assert g["firsts"] == "tests 3/8, all firsts 3/8"
    assert nd.score(rs[:5])["landed_of_5"] == 3          # 3 landed of the first 4 tests


def test_no_test_no_score() -> None:
    g = nd.score([row(1, True, "learn"), row(2, False, "learn", shown=True)])
    assert (g["landed_of_5"], g["tests"], g["preview"], g["tried"]) == (None, 0, 2, 1)
    assert g["firsts"] == "tests 0/0, all firsts 1/1"


def test_a_row_before_stages_is_aim() -> None:
    assert nadescore.tested({"stage": None}) and nadescore.tested({}) and nadescore.tested({"stage": "call"})
    assert not nadescore.tested({"stage": "learn"})
