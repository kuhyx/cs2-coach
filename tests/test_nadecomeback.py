"""A lineup that leaves on misses comes back at the exact angles, and 2 bounces in a row put the next
try there (NadeDrill Comeback.cs, review 1797683317)."""
from __future__ import annotations

from coach import nadecomeback as cb
from coach import naderetest, nadescore


def row(label: str, level: str, view: str | None = None, landed: bool = False, **k: object) -> dict:
    return {"spot": ord(label) - 64, "label": label, "level": level, "view": view or level, "landed": landed, "first": False, "passed": False,
            "result": "landed" if landed else "missed", "shown": (view or level) == "learn"} | k


def back(label: str, why: str = cb.LEFT) -> list[dict]:
    return [row(label, lv, v, retest=True, retest_why=why) for lv, v, _ in cb.STEPS]


BOUNCED = [row("A", "blind", first=True, result="missed", how="stuck"), row("A", "hints", result="bounced"),
           row("A", "hints", result="bounced"), row("A", "learn", result="bounced"), row("A", "hints", result="bounced")]
OTHERS = [row(x, "blind", landed=True, first=True, passed=True) for x in "BCD"]


def test_a_repeated_learn_throw_is_one_rung() -> None:
    """A void learn throw (NadeDrill LearnVoid.cs) is thrown again: the comeback's rungs still read learn, hints, blind."""
    again = back("A")
    again.insert(0, row("A", "learn", "learn", retest=True, retest_why=cb.LEFT, learn_void=True))
    assert len(again) == 4 and cb.steps(again) == cb.STEPS == cb.steps(back("A"))
    rows = BOUNCED + OTHERS + again
    assert all(ok for _, ok in cb.checks(rows))
    assert cb.steps(back("A")[1:]) != cb.STEPS


def test_bounced_run_then_exact_angles() -> None:
    assert cb.bounced_learns(BOUNCED) == [(True, BOUNCED[3])]
    wrong = BOUNCED[:3] + [row("A", "hints", result="bounced")]
    assert cb.bounced_learns(wrong)[0][0] is False
    assert cb.bounced_learns(BOUNCED[:3]) == []   # the spot moved on: no next try of it
    assert cb.bounced_learns(BOUNCED[1:2] + OTHERS[:1]) == []


def waited(label: str, s: float, why: str = cb.LEFT) -> list[dict]:
    rs = back(label, why)
    rs[0]["wait_s"] = s
    return rs


def test_comeback_after_three_spots() -> None:
    rows = BOUNCED + OTHERS + waited("A", 9.6)
    assert all(ok for _, ok in cb.checks(rows))
    assert cb.comebacks(rows) == [(8, rows[8:])]
    assert not cb.checks(BOUNCED + OTHERS[:2] + back("A") + OTHERS[2:])[1][1]   # 2 spots later only
    assert cb.spaced(BOUNCED + back("A"), 5)          # no other spot left: back once it was due
    assert cb.spaced(BOUNCED + OTHERS[:1] + back("A"), 6)   # the lap's last spot, then the wait (e2e)
    assert not cb.spaced(back("A"), 0)                # no row of its own before
    assert not cb.checks(BOUNCED + OTHERS + back("A")[:2])[1][1]   # no blind retest
    assert not cb.checks(BOUNCED + OTHERS)[1][1]      # none came back
    stray = OTHERS[:1] + [row("B", "blind", retest_why=cb.LEFT)]
    assert cb.comebacks(stray) == [(1, stray[1:])]
    assert not cb.checks(BOUNCED + OTHERS + back("A") + [row("B", "blind", retest_why="landed_with_marks")])[1][1]
    assert not cb.checks(BOUNCED + OTHERS + back("A") + [row("B", "retest", retest=True, retest_why="x")])[1][1]


def test_only_the_blind_throw_is_a_scored_retest() -> None:
    rows = BOUNCED + OTHERS + back("A") + back("B", "landed_with_marks")[2:]
    assert nadescore.retests(rows) == "0/2"
    plain = [row("C", "blind", landed=True, first=True), row("B", "hints", landed=True), row("B", "hints", landed=True),
             row("C", "blind", landed=True, first=True), row("D", "blind", landed=True, first=True),
             *back("B", "landed_with_marks")[2:]]
    assert all(ok for _, ok in naderetest.checks(plain + back("A")))   # a comeback is no plain retest's spacing


def test_the_wait_is_capped_and_logged_once() -> None:
    """Review 1797711069: the comeback waited 90 s with a knife (Wait.cs)."""
    assert cb.waited(BOUNCED + waited("A", cb.COMEBACK_WAIT_S))
    assert cb.waited(OTHERS + [back("B", "landed_with_marks")[2] | {"wait_s": cb.RETEST_WAIT_S}])   # a plain retest's longer cap
    assert not cb.waited(BOUNCED + back("A"))                   # due to wait (no "t": not shown overdue), none logged
    assert not cb.waited(BOUNCED + OTHERS)                      # no retest once no other spot was left
    left = BOUNCED[:-1] + [BOUNCED[-1] | {"t": 0.0}]
    assert cb.waited(left + [OTHERS[0] | {"t": 20.0}] + back("A"))      # overdue by the lap's end: taken at once
    assert not cb.waited(left + [OTHERS[0] | {"t": 2.0}] + back("A"))   # 8 s still to wait: no wait_s fails
    assert cb.waited(left + [OTHERS[0] | {"t": 2.0}] + waited("A", 8.1))
    plain = [row("B", "hints", landed=True, t=0.0), row("C", "blind", landed=True, first=True, t=10.0)]
    assert not cb.waited(plain + [back("B", "landed_with_marks")[2]])   # 30 s cap: 10 s in, it had to wait
    assert cb.waited(plain[:1] + [plain[1] | {"t": 40.0}] + [back("B", "landed_with_marks")[2]])
    assert not cb.due_wait(back("A"), 0)                        # no plain row of its own before
    assert not cb.due_wait(BOUNCED + OTHERS + back("A"), 8)     # 3 spots in between: due by the spots
    assert not cb.waited(BOUNCED + waited("A", 90.0))           # the old 90 s
    assert not cb.waited(BOUNCED + waited("A", 0.0))
    assert not cb.waited(OTHERS[:1] + [OTHERS[1] | {"wait_s": 5.0}])   # not a retest
    late = back("A")
    late[1]["wait_s"] = 5.0
    assert not cb.waited(BOUNCED + late)                        # on its second row


def test_the_wait_check_counts_waited_and_overdue() -> None:
    """The e2e log shows whether the 10 s / 30 s caps ran live (its rows sit in a tmp dir)."""
    assert cb.wait_summary(BOUNCED + waited("A", 9.84)) == "1 waited: 9.8 s; 0 overdue"
    left = BOUNCED[:-1] + [BOUNCED[-1] | {"t": 0.0}]
    assert cb.wait_summary(left + [OTHERS[0] | {"t": 20.0}] + back("A")) == "0 waited; 1 overdue"
    two = BOUNCED + waited("A", 9.8) + [back("B", "landed_with_marks")[2] | {"wait_s": 28.1}]
    assert cb.wait_summary(two) == "2 waited: 9.8 s, 28.1 s; 0 overdue"
    assert "(1 waited: 9.6 s; 0 overdue)" in cb.checks(BOUNCED + OTHERS + waited("A", 9.6))[2][0]
