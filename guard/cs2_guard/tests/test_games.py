"""Game minutes: drills never pay them (kuhy, 2026-12-18: "a + b please")."""

from datetime import date, datetime

from cs2_guard import _games, _verdict
from cs2_guard._constants import MATCH

from .conftest import World

SAT, SUN, MON = date(2026, 12, 19), date(2026, 12, 20), date(2026, 12, 21)


def test_the_plan_week_runs_monday_to_sunday() -> None:
    assert _games.week_start(SUN) == date(2026, 12, 14)
    assert _games.week_start(MON) == MON
    assert _games.week_start(date(2026, 12, 27)) == MON


def test_only_sunday_asks_games_at_most_its_quota() -> None:
    """kuhy, 2027-01-02: "Force me to play ranked only on Sunday, before that lets not force me"."""
    assert _games.asks(date(2026, 12, 18), {}) == 0  # Friday: no due
    assert _games.asks(date(2026, 12, 13), {}) == 0  # before the rule
    assert _games.asks(SAT, {}) == 0
    assert _games.asks(SUN, {}) == 130  # 180 due, Sunday's quota caps it
    assert _games.asks(SUN, {"2026-12-16": 60, "2026-12-19": 30}) == 90  # earlier matches count
    assert _games.asks(MON, {}) == 0  # a new week: nothing due before its Sunday
    assert _games.owed(SUN, {"2026-12-19": 90, "2026-12-20": 40}) == 50


def test_a_free_day_asks_no_games(world: World) -> None:
    world.free.add(SUN)
    assert _games.asks(SUN, {}) == 0


def test_drills_cannot_pay_the_game_minutes(world: World) -> None:
    world.credit(SAT, 200)
    v = _verdict.decide(datetime(2026, 12, 19, 12).astimezone())
    assert (v.locked, v.reason, v.games_ask) == (False, "quota met", 0)  # Saturday: drills are enough
    noon = datetime(2026, 12, 20, 12).astimezone()
    world.credit(SUN, 200)
    v = _verdict.decide(noon)
    assert (v.locked, v.reason, v.games, v.games_ask) == (True, "game minutes owed", 0, 130)
    world.credit(SUN, 130, drill=MATCH)
    v = _verdict.decide(noon)
    assert (v.locked, v.reason, v.games) == (False, "quota met", 130)


def test_the_lock_and_status_show_the_game_minutes(world: World, capsys) -> None:
    import tkinter as tk  # noqa: PLC0415

    from cs2_guard import _cli  # noqa: PLC0415
    from cs2_guard._lock_view import build_lock, fill_vars, make_vars  # noqa: PLC0415

    world.credit(SUN, 30, drill=MATCH)
    assert _cli.main(["status", "--at", "2026-12-20T12:00"]) == 0
    assert capsys.readouterr().out == (
        "locked: game minutes owed (2026-12-20: 30/130 verified CS2 min, games 30/130 min)\n")
    root = tk.Tk()
    try:
        shared = make_vars(root)
        fill_vars(shared, _verdict.decide(datetime(2026, 12, 20, 12).astimezone()))
        assert shared.minutes.get() == "30 / 130 min\nRanked: 30 / 130 min"
        items = [{"drill": "dm", "name": "DM", "minutes": 10, "done": False}]
        column = build_lock(root, shared, items, lambda _d: None, games_first=True)
        rows = {str(w).split("row_")[-1]: w for w in column.winfo_children() if "row_" in str(w)}
        buttons = {d: next(b for b in r.winfo_children() if isinstance(b, tk.Button))
                   for d, r in rows.items()}
        assert buttons["match"].cget("bg") != buttons["dm"].cget("bg")
    finally:
        root.destroy()


def test_an_open_gate_caps_the_week_at_an_hour_by_sunday(monkeypatch) -> None:
    from cs2_guard import _drills  # noqa: PLC0415

    monkeypatch.setattr(_drills, "week_cap", lambda day: 60)
    assert (_games.due(SAT), _games.due(SUN), _games.due(MON)) == (0, 60, 0)
    assert _games.asks(SUN, {"2026-12-15": 60}) == 0  # Tuesday's hour pays the week
    assert _games.asks(SUN, {"2026-12-19": 20}) == 40
    assert _games.due(date(2026, 12, 18)) == 0  # Friday: no due


def test_unreadable_gates_ask_the_full_games(monkeypatch, caplog) -> None:
    from cs2_guard import _drills  # noqa: PLC0415

    def broken(day: date) -> int:
        raise ValueError(day)

    monkeypatch.setattr(_drills, "week_cap", broken)
    assert _games.due(SUN) == 180
    assert "cannot read the drill gates" in caplog.text


def test_extra_game_minutes_carry_into_the_next_weeks(monkeypatch) -> None:
    """kuhy, 2026-12-21: 1.6 h of a 1 h week; the 36 min left over lower the next week's dues."""
    from cs2_guard import _drills  # noqa: PLC0415

    monkeypatch.setattr(_drills, "week_cap", lambda day: 60)
    last = {"2026-12-19": 60, "2026-12-20": 36}
    assert _games.carry(MON, last) == 36
    assert (_games.asks(date(2026, 12, 26), last), _games.asks(date(2026, 12, 27), last)) == (0, 24)
    assert _games.carry(date(2026, 12, 28), {**last, "2026-12-27": 24}) == 0
    big = {"2026-12-19": 150}  # 2.5 h: the next week is full, 30 min go on to the one after
    assert (_games.carry(MON, big), _games.asks(date(2026, 12, 27), big)) == (90, 0)
    assert _games.carry(date(2026, 12, 28), big) == 30
    assert _games.carry(MON, {}) == 0
