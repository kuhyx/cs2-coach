"""coach.rmlength: a shot at Recoil Master's length buttons is no new setting (idea 1798652118-2). The sprays
are his, as hits/fired(off): off = the shots at the board before it, none written = 0, "?" = SESS cannot tell."""
from __future__ import annotations

import re

from test_sprayframes import spray

from coach import rmladder as R
from coach import rmlength


def read(said: str, gun: str | None = "ak47", ln: rmlength.Length | None = None) -> str:
    """Each spray's length(off) after it."""
    ln, rs = ln or rmlength.Length(), []
    for i, x in enumerate(said.split()):
        hit, of, off = re.fullmatch(r"(\d+)/(\d+)(?:\((\d+|\?)\))?", x).groups()
        rs.append(spray(i, gun, 50, int(hit), int(of), off=None if off == "?" else int(off or 0)))
        ln.see(rs[-1])
    return " ".join(f"{r['length']}" + (f"({'?' if r['off'] is None else r['off']})" if r["off"] != 0 else "") for r in rs)


def test_one_shot_for_each_two_bullets() -> None:
    assert read("12/30(?) 30/30(5) 28/30(1) 28/28(2) 26/26(1) 24/24(1) 13/16(4) 14/14(1) 12/12(1) 13/14(1)") == (
        "30(?) 30(5) 30(1) 28(1) 26 24 16 14 12 14")  # 18:36 to 18:43; the second shot before 28/28 was another button
    assert read("30/30(3) 29/30(1) 31/30") == "30(3) 30(1) 30"  # the length stays: every shot is another button


def test_let_go_early_keeps_the_length() -> None:
    assert read("30/30 28/28(1) 11/16 28/28(1) 31/30(2)") == "30 28 28 28(1) 30(1)"  # 18:55
    assert read("30/30 17/17(8) 21/29(1)") == "30 30(8) 30(1)"  # an odd count is no length


def test_shots_before_a_burst_at_the_board_count_for_the_next_spray() -> None:
    assert read("0/2(9) 0/7(8) 0/10(7) 0/14(11) 2/2(4) 4/4(1) 6/6(1)") == "30(9) 30(8) 30(7) 30(1) 2 4 6"  # 19:39
    assert read("26/30 0/2(16) 2/2 4/4(1)") == "30 30(2) 2 4"
    assert read("22/30 2/2(23) 4/4(1)") == "30 2(9) 4"
    assert read("30/30 7/14(3) 24/24") == "30 30 24"  # let go early after the shots: they count for the next one


def test_a_wrong_reading_gives_the_shots_back() -> None:
    assert read("25/28(2) 25/26 25/26 29/30") == "28(2) 28 28 30"  # M4A4, 15:48: he let go at 28, the length was 30
    assert read("28/28(1) 28/28 30/30") == "28 28 30"  # the second 28 made it sure: he took the gun from the rack
    assert read("16/16(7) 0/2 21/29(1)") == "16(7) 16 30(1)"  # an odd count: rounded up


def test_no_telling_takes_an_even_count() -> None:
    assert read("24/24(?) 26/26(1) 23/23(?)") == "24(?) 26 26(?)"
    assert read("0/1(?) 10/10 12/12(1)") == "30(?) 10 12"


def test_a_new_gun_starts_at_its_magazine() -> None:
    ln = rmlength.Length()
    assert read("30/30 24/24(3)", "ak47", ln) == "30 24"
    assert read("18/20(3) 20/20(1) 18/18", "m4a1_silencer", ln) == "20(3) 20(1) 20"
    assert read("7/7(9)", "deagle", ln) == read("10/10(9)", None, ln) == "None(9)"  # not on the ladder: as printed
    assert read("30/30(4)", "ak47", ln) == "30(4)"


def lengths(guns_t: list, *said: str) -> list[tuple[int | None, int | None]]:
    lines = [(10.0 * i, f"| Hits/Fired: {x}") for i, x in enumerate(said)]
    return [(r["length"], r["off"]) for r in R.rows(lines, [], guns_t)]


def test_the_ladders_rows_have_it() -> None:
    ak = [[0.0, "weapon_ak47"]]
    assert lengths(ak, "30/30 | SESS: 30/30", "28/28 | SESS: 58/59", "28/28 | SESS: 28/28", "30/30 | SESS: 58/60") == [
        (30, None), (28, 0), (30, 0), (30, 2)]  # the third: the map loaded again, at 30
    assert lengths([], "30/30 | SESS: 30/30", "28/28 | SESS: 58/59") == [(None, None), (None, 1)]


def test_a_length_press_clears_nothing() -> None:
    """2026-12-30, 19:06: 28 back to 30 was one shot, and the clean 30/30 after it no new setting; any other was."""
    rs = [spray(i, "ak47", 50, n, n, off=o, clean=n == 30) for i, (n, o) in enumerate([(30, 0), (28, 1), (30, 1), (30, 1)])]
    assert R.walk([dict(r) for r in rs], {"ak47": 12})["ladder"]["ak47"] == 15
    ln = rmlength.Length()
    for r in rs:
        ln.see(r)
    assert R.walk(rs, {"ak47": 12})["ladder"]["ak47"] == 14
