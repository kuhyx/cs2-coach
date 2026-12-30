"""coach/dmslump.py: deaths in a row without a kill, on the review line and the DM strip."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from coach import dmdrill, dmlast, dmlate, dmqueue, dmslump

SPEC = importlib.util.spec_from_file_location("dmstrip", Path(__file__).resolve().parent.parent / "tools" / "dmstrip.py")
dmstrip = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dmstrip)

A = {"drill": "dm", "mode": "deathmatch"}


def post(t: float, kills: int, deaths: int, **over) -> dict:
    return {"t": t, "me": True, "mode": "deathmatch", "map": "de_dust2", "phase": "live",
            "kills": kills, "deaths": deaths} | over


def dying(n: int, t: float = 0, kills: int = 0, deaths: int = 0, **over) -> list[dict]:
    return [post(t + i, kills, deaths + i, **over) for i in range(n + 1)]


def test_a_kill_ends_the_run_and_a_death_in_the_same_post_counts_one() -> None:
    s = dying(6) + [post(10, 1, 7)]
    assert dmslump.walk(A, s) == ([6], 1, 10)
    assert dmslump.walk(A, dying(5) + [post(10, 1, 5)]) == ([5], 0, 5)
    assert dmslump.walk(A, []) == ([], 0, 0.0)


def test_a_spectated_player_is_not_him_and_times_the_death() -> None:
    other = post(5.5, 30, 40, me=False)
    s = dying(5) + [other, post(5.7, 99, 99, me=False), post(8, 0, 6)]
    assert dmslump.walk(A, s) == ([], 6, 5.5)


def test_a_new_map_warmup_menu_or_match_ends_the_run_but_no_suicide() -> None:
    for end in (post(20, 0, 9, map="de_inferno"), post(20, 0, 0), post(20, 0, 9, phase="gameover"),
                {"t": 20, "me": True, "mode": None, "map": None}):
        assert dmslump.walk(A, dying(6) + [end])[:2] == ([6], 0)
    assert dmslump.walk(A, dying(4, kills=3) + [post(20, 2, 5)])[:2] == ([], 5)


def test_rules_and_the_review_line() -> None:
    s = dying(5) + [post(9, 1, 5)] + dying(7, t=10, kills=1, deaths=5)
    k = dmslump.keep(A, s)
    assert k == {"slump": 7, "slump_t": 17, "slump_runs": [5, 7]}
    assert dmslump.line(k) == "; runs of 5+ deaths without a kill: 5, 7"
    assert dmslump.line({}) == dmslump.line({"slump_runs": []}) == ""
    assert dmdrill.report(k).endswith("; runs of 5+ deaths without a kill: 5, 7")


def test_the_strip_reads_slump_from_the_death_until_the_next_first_shot() -> None:
    st = {"text": "0 stopped, 1/5", "shot_at": 90}
    seen = [dmslump.see(st, s) for s in dying(4, t=96)]
    assert seen == [None] * 5 and dmstrip.line(st) == "0 stopped, 1/5"
    assert dmslump.see(st, post(101, 0, 5)) == dmslump.ADVICE.format(5)
    assert dmstrip.line(st) == "SLUMP 5"
    assert dmslump.see(st, post(101, 0, 5)) is None and dmstrip.line(st) == "SLUMP 5"  # the same post again
    st["shot_at"] = 102
    assert dmstrip.line(st) == "0 stopped, 1/5"
    assert dmslump.see(st, post(105, 0, 6)) is None and dmstrip.line(st) == "SLUMP 6"  # advice once a run
    st |= {"warn": "BUY M4A1-S", "warn_gun": "weapon_mp9", "gun": "weapon_mp9"}
    assert dmstrip.line(st) == "BUY M4A1-S"
    st["warn"] = None
    dmslump.see(st, post(110, 1, 6))  # a kill
    assert dmstrip.line(st) == "0 stopped, 1/5"


def test_a_noted_post_reaches_the_strip_and_a_first_shot_takes_the_line_back(tmp_path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last_gsi.json")
    st: dict = {"misses": 0, "on": True}
    shots, watch = dmlast.Live(), dmlate.Watch()
    for s in dying(5, t=100):
        dmqueue.note(s | {"hp": 100, "gun": "weapon_ak47", "ammo": 30})
        dmstrip.late(st, shots, watch)
    assert "hold one angle, take one stopped shot" in capsys.readouterr().out
    assert dmstrip.line(st) == "SLUMP 5"
    dmstrip.heard(st, shots, watch, (1000, "b+", "1"))
    assert st["shot_at"] > 105 and dmstrip.line(st).endswith("stopped, 0/1")
