"""coach/dmboard.py: a click on the open scoreboard is no shot, on the strip and in the score."""
from __future__ import annotations

import gzip
import importlib.util
from pathlib import Path

from coach import dmboard, dmbursts, dmlast, dmshots

SPEC = importlib.util.spec_from_file_location("dmstrip_board", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)

U = 1_800_000_000.0


def board(*events) -> dmboard.Board:
    b = dmboard.Board()
    for kind, code in events:
        b.feed(kind, code)
    return b


def test_the_cursor_needs_a_right_click_while_tab_is_held() -> None:
    assert board(("k+", "Tab")).tab and not board(("k+", "Tab"), ("b+", "1")).cursor
    assert not board(("b+", "3"), ("k+", "Tab")).cursor  # a zoom before Tab
    assert board(("k+", "Tab"), ("b+", "3"), ("b-", "3")).cursor  # it stays until Tab is let go
    gone = board(("k+", "Tab"), ("b+", "3"), ("k-", "Tab"))
    assert not gone.cursor and not gone.tab
    assert not board(("k+", "Tab"), ("b+", "3"), ("k+", "Tab")).cursor  # a lost release: a new hold starts clean
    assert not board(("b+", "Tab")).tab


def press(live: dmlast.Live, t: int) -> str | None:
    said = live.feed(t, "b+", "1")
    live.feed(t + 50, "b-", "1")
    return said


def test_live_takes_no_shot_from_the_cursor_but_keeps_every_other_click() -> None:
    live = dmlast.Live()
    live.feed(1000, "k+", "Tab")
    assert press(live, 1100)  # Tab alone: the gun fires
    live.feed(1800, "b+", "3")
    assert press(live, 2000) is None and len(live.shots) == 1
    live.feed(2100, "k-", "Tab")
    assert press(live, 2150) and len(live.shots) == 2  # the board click started no 500 ms gap
    dead = dmlast.Live()
    dead.context("weapon_ak47", 0)
    dead.feed(1, "k+", "Tab")
    dead.feed(2, "b+", "3")
    assert dead.idle()


def keylog(tmp_path: Path, rows: list[tuple[int, str, str]]) -> Path:
    p = tmp_path / "k.csv.gz"
    with gzip.open(p, "wt") as f:
        f.write(f"# anchor unix={U} xtime=0\n" + "".join(f"{t},{k},{c},,\n" for t, k, c in rows))
    return p


ROWS = [(1000, "b+", "1"), (1050, "b-", "1"),
        (2000, "k+", "Tab"), (2100, "b+", "3"), (2200, "b+", "1"), (2250, "b-", "1"),
        (2900, "b+", "1"), (2950, "b-", "1"), (3000, "k-", "Tab"),
        (4000, "b+", "1"), (4050, "b-", "1")]


def test_the_score_counts_board_clicks_apart(tmp_path) -> None:
    logs = [keylog(tmp_path, ROWS)]
    clicks = [(U + t / 1000, k, c) for t, k, c in ROWS if k.startswith("b")]
    marked = dmboard.mark(logs, clicks)
    assert [c for _, k, c in marked if k == "b+"] == ["1", "3", "board", "board", "1"]
    wins = [(U, U + 10)]
    bc = dmbursts.count(marked, [], wins)
    assert (bc["presses"], bc["bursts"], bc["board_clicks"], len(bc["holds_ms"])) == (2, 2, 2, 2)
    assert dmbursts.line(bc).endswith(", 2 more on the open scoreboard (no shot)")
    assert "scoreboard" not in dmbursts.line(bc | {"board_clicks": 0})
    got = dmshots.first(logs, wins, [], shots := [], {}, {})
    assert got["first_shots"] == 2 and [round(t - U) for t, _ in shots] == [1, 4] and got["follow_ups"] == 0
    assert dmboard.mark(logs, []) == []


def test_tab_before_the_first_click_counts(tmp_path) -> None:
    logs = [keylog(tmp_path, ROWS)]
    assert dmboard.mark(logs, [(U + 2.2, "b+", "1")]) == [(U + 2.2, "b+", "board")]


def test_the_strip_hides_on_tab_and_starts_no_spray_from_the_board(monkeypatch) -> None:
    sprays = []
    monkeypatch.setattr(dmstrip.dmspray, "heard", lambda st, ev, now: sprays.append(ev))
    st, live = {"on": True, "away": False, "text": None}, dmlast.Live()
    watch = dmstrip.dmlate.Watch()
    for ev in [(1000, "k+", "Tab"), (1100, "b+", "3"), (1200, "b+", "1"), (1300, "b-", "1")]:
        dmstrip.heard(st, live, watch, ev)
    assert st["tab"] and st["text"] is None and sprays == [(1000, "k+", "Tab"), (1100, "b+", "3"), (1300, "b-", "1")]
    dmstrip.heard(st, live, watch, (1400, "k-", "Tab"))
    assert not st["tab"]
