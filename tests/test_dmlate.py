"""coach.dmlate (review 1798638284): a click just before GSI reports the death is a dead click, in the
score, the session review and on the strip."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from coach import dmdead, dmdrill, dmhint, dmlast, dmlate, dmnokill, dmqueue, dmshots, dmwatch
from tests.test_dmshots import log
from tests.test_dmstrip import dmstrip

AK = "weapon_ak47"


def s(t: float, ammo: int | None = 30, hp: int = 100, kills: int = 0, gun: str | None = AK, me: bool = True) -> dict:
    return {"t": t, "me": me, "hp": hp, "kills": kills, "gun": gun, "ammo": ammo,
            "map": "de_dust2", "mode": "deathmatch"}


DEATH = s(10.5, None, 0, gun=None)  # the click is at 10.0, the death post 0.5 s later


def verdict(*between: dict, before: dict | None = None, kills_t: tuple = ()) -> str:
    return dmlate.judge(10.0, 10.5, [before or s(9.8), *between, DEATH], kills_t)


def test_judge_reads_the_magazine_before_and_after_the_click() -> None:
    assert verdict(s(10.3, 29)) == "fired"  # a real shot just before dying
    assert verdict(s(10.3)) == "dry"
    assert verdict(s(10.1)) == "unknown"  # too early to show the bullet
    assert verdict() == "unknown"  # no post between
    assert verdict(s(10.3, gun="weapon_glock")) == "unknown"
    assert verdict(s(10.3, 30), before=s(9.8, 12)) == "unknown"  # a reload
    assert verdict(s(10.3, 0), before=s(9.8, 0)) == "unknown"
    assert dmlate.judge(10.0, 10.5, [s(10.3), DEATH]) == "unknown"  # nothing from before
    assert verdict(s(10.3), s(10.4, 29)) == "fired"  # the drop may come in the second post
    assert verdict(s(10.3, me=False)) == "unknown"
    assert verdict(s(10.6, 29)) == "unknown"  # after the death post: not read


def test_judge_keeps_a_shot_that_got_a_trade_kill() -> None:
    assert dmlate.judge(10.0, 10.5, [s(9.8), s(10.5, None, 0, kills=1, gun=None)]) == "fired"
    assert verdict(s(10.3), kills_t=(10.4,)) == "fired"
    assert verdict(s(10.3), kills_t=(9.0, 11.0)) == "dry"


# clicks at 101.0 (long before), 110.0 (0.5 s before the death), 110.7 (dead)
CLICKS = ["1000,b+,1,,", "10000,b+,1,,", "10700,b+,1,,"]
SPAN = [(110.5, 113.0)]
WINS = [(100.0, 120.0)]


def samples(after: int | None) -> list[dict]:
    mid = [] if after is None else [s(110.3, after)]
    return [s(100.0), s(109.8), *mid, s(110.5, None, 0, gun=None), s(113.0)]


def first(tmp_path: Path, smp: list[dict], clicks: list[str] = CLICKS, late: tuple = ((), None)) -> dict:
    return dmshots.first([log(tmp_path, clicks)], WINS, smp, [], {}, {}, SPAN, late)


def test_the_score_keeps_drops_or_leaves_out_the_late_shot(tmp_path: Path) -> None:
    fired, dry, unknown = (first(tmp_path, samples(a)) for a in (29, 30, None))
    assert (fired["first_shots"], fired["dead_clicks"], fired["late_t"]) == (2, 1, [[110000, "fired", "still"]])
    assert (dry["first_shots"], dry["dead_clicks"], dry["late_t"]) == (1, 2, [[110000, "dry", "still"]])
    assert (unknown["first_shots"], unknown["dead_clicks"], unknown["late_t"]) == (1, 1, [[110000, "unknown", "still"]])
    assert "moving_range" not in fired and "moving_range" not in dry  # nothing left out unseen


MOVING = [CLICKS[0], "9000,k+,d,,", *CLICKS[1:]]  # D is down at the click before the death


def test_the_moving_share_is_also_said_with_the_unknown_clicks(tmp_path: Path, monkeypatch) -> None:
    got = first(tmp_path, samples(None), MOVING)
    assert (got["first_shots"], got["moving_pct"]) == (1, 0.0)  # the measured share, the check's, is as before
    assert got["late_t"] == [[110000, "unknown", "moving"]]
    assert got["moving_range"] == {"pct": 0.0, "with_unknown_pct": 50.0, "unknown": 1}
    rules = dmdead.keep(SPAN, got)
    assert (rules["late_t"], rules["moving_range"]) == (got["late_t"], got["moving_range"])
    said = "moving 0 %, 50 % with 1 unknown click before a death"
    assert dmdrill.report(rules).endswith(f"; late clicks: 0 fired / 0 dry / 1 unknown; {said}")
    assert dmlate.live(rules) == " · M" + said[1:]
    assert first(tmp_path, samples(30), MOVING)["late_t"] == [[110000, "dry", "moving"]]
    monkeypatch.setattr(dmshots.inputs, "no_shot_windows", lambda: [(109.0, 111.0)])  # a no-shot drill's click
    assert "moving_range" not in first(tmp_path, samples(None), MOVING)


def test_the_moving_range_counts_only_clicks_inside_the_windows() -> None:
    late = [[110000, "unknown", "moving"], [130000, "unknown", "moving"], [111000, "unknown", "still"], [112000, "fired", "moving"]]
    mine = [(101.0, "moving"), (102.0, "still"), (103.0, "counter"), (112.0, "moving")]
    got = dmlate.keep(late, mine, WINS, [])
    assert got == {"late_t": late, "moving_range": {"pct": 50.0, "with_unknown_pct": 50.0, "unknown": 2}}
    assert dmlate.share(got) == "moving 50 %, 50 % with 2 unknown clicks before a death"
    assert dmlate.keep([], mine, WINS, []) == {}


def test_a_session_from_before_the_range_reads_as_it_did() -> None:
    old = {"late_t": [[110000, "unknown"], [111000, "dry"]]}
    assert dmlate.line(old) == "; late clicks: 0 fired / 1 dry / 1 unknown"
    assert dmlate.live(old) == dmlate.line({}) == dmlate.live({}) == ""


def test_between_maps_his_console_says_it_and_the_strip_does_not(monkeypatch) -> None:
    said = []
    monkeypatch.setattr(dmhint.dmblock, "watch", lambda a, ev, now: (0, "queued", "Map 2"))
    monkeypatch.setattr(dmhint.dmconsole, "once", lambda a, text: said.append(text))
    rules = {"moving_range": {"pct": 27.5, "with_unknown_pct": 32.3, "unknown": 64}}
    assert dmhint.hint({"drill": "dm", "started": 1.0}, {"seen_map": True, "rules": rules}, 2.0) == dmhint.SEARCHING
    assert said == ["Between maps: Map 2 · Moving 27.5 %, 32.3 % with 64 unknown clicks before a death"]


def test_a_dry_click_has_no_follow_ups(tmp_path: Path) -> None:
    clicks = [*CLICKS[:2], "10300,b+,1,,"]
    assert first(tmp_path, samples(29), clicks)["follow_ups"] == 1
    assert first(tmp_path, samples(30), clicks)["follow_ups"] == 0


def test_the_session_review_keeps_the_scores_verdicts(tmp_path: Path) -> None:
    logs = [log(tmp_path, CLICKS)]
    ev = {"guns_t": [[100.0, AK]], "kills_t": [], "rules": {"dead_t": [list(SPAN[0])]}}
    assert dmshots.of({"evidence": ev}, logs, WINS)["first_shots"] == 1  # an old record: no ammo, unknown
    assert dmshots.of({"evidence": ev | {"kills_t": [110.2]}}, logs, WINS)["first_shots"] == 2
    ev["rules"]["late_t"] = [[110000, "fired"]]
    got = dmshots.of({"evidence": ev}, logs, WINS)
    assert (got["first_shots"], got["late_t"]) == (2, [[110000, "fired", "still"]])  # its class from the replay
    ev["rules"]["late_t"] = [[100000, "unknown"]]  # scored when the window was shorter: 110.0 was no late click
    assert dmshots.of({"evidence": ev}, logs, WINS)["first_shots"] == 2


def test_a_map_with_no_kill_keeps_the_verdicts(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(dmnokill.dmmaps, "split", lambda smp, wins: [wins, []])
    f = {"dead_clicks": 2, "late_t": [[110000, "dry", "still"]], "moving_range": {"pct": 1.0, "with_unknown_pct": 2.0, "unknown": 3}}
    got = dmnokill.first(f, [{"kills": 3}, {"kills": 0}], samples(30), WINS, [log(tmp_path, CLICKS)], SPAN)
    assert (got["first_shots"], got["dead_clicks"], got["late_t"]) == (1, 2, [[110000, "dry", "still"]])
    assert "moving_range" not in got  # over the maps with a kill, as moving_pct


def test_the_strip_takes_the_shot_back_when_the_death_arrives(tmp_path: Path, monkeypatch, capsys) -> None:
    now = [100.0]
    monkeypatch.setattr(dmstrip.time, "time", lambda: now[0])
    live, watch = dmlast.Live(), dmlate.Watch()
    st: dict = {"on": True, "text": None}
    path = tmp_path / "last_gsi.json"
    dmstrip.late(st, live, watch, path)  # no post yet

    def post(smp: dict) -> None:
        path.write_text(json.dumps(smp))
        dmstrip.late(st, live, watch, path)
        dmstrip.late(st, live, watch, path)  # the same post again: nothing new

    def click(t: float) -> None:
        now[0] = t
        dmstrip.heard(st, live, watch, (round(t * 1000), "b+", "1"))

    post(s(100.0))
    click(101.0)
    first_line = st["text"]
    post(s(109.8))
    click(110.0)
    assert st["text"] != first_line and len(live.shots) == 2
    post(s(110.3))
    post(s(110.5, None, 0, gun=None))
    assert [t for t, _ in live.shots] == [101000] and st["text"] == first_line
    assert "fired nothing" in capsys.readouterr().out

    post(s(113.0))
    click(114.0)
    post(s(114.3, 29))
    post(s(114.5, None, 0, gun=None))  # he fired, then died
    assert [t for t, _ in live.shots] == [101000, 114000]

    live.shots.clear()
    post(s(117.0))
    click(118.0)
    post(s(118.4, me=False))  # his killer's view, nothing about the shot: unknown
    assert live.shots == [] and st["text"] is None


def test_the_strip_and_the_score_name_the_same_first_shots_around_a_death(tmp_path: Path, monkeypatch) -> None:
    """Review 1798833068, t=371.9 and t=481.87: a click just after the death post, before the keys' next look."""
    now = [100.0]
    monkeypatch.setattr(dmstrip.time, "time", lambda: now[0])
    live, watch = dmlast.Live(), dmlate.Watch()
    st: dict = {"on": True, "text": None}
    path = tmp_path / "last_gsi.json"
    posts = [s(100.0, 30), s(102.5, None, 0, gun=None), s(104.0, 30), s(106.5, 29, me=False), s(108.0, 30)]
    clicks = [101.0, 102.6, 105.0, 106.6, 109.0]
    for _, smp in sorted([(p["t"], p) for p in posts] + [(c, None) for c in clicks], key=lambda e: e[0]):
        if smp:
            path.write_text(json.dumps(smp))
            dmstrip.late(st, live, watch, path)
        else:
            now[0] = _
            dmstrip.heard(st, live, watch, (round(_ * 1000), "b+", "1"))
    events = [(c, "b+", "1") for c in clicks]
    monkeypatch.setattr(dmshots.inputs, "input_events", lambda *a: events)
    score = dmshots.replay([], [(100.0, 110.0)], posts, [(102.5, 104.0), (106.5, 108.0)])
    assert [t for t, _ in live.shots] == [t for t, _ in score.shots] == [101000, 105000, 109000]


def test_the_strip_takes_back_a_shot_clicked_while_dead(monkeypatch) -> None:
    """One that got in before the strip read the death post, and one the respawn post shows was dead."""
    live, watch = dmlast.Live(), dmlate.Watch()

    def shot(u: float) -> None:
        live.shots.append((round(u * 1000), "still"))
        watch.shot(round(u * 1000), u)

    watch.post(s(100.0), live)
    watch.post(s(101.0, None, 0, gun=None), live)
    shot(101.2)
    assert watch.post(s(101.5, None, 0, gun=None), live) and live.shots == []
    shot(101.8)
    shot(102.5)  # after the respawn post
    assert watch.post(s(102.0), live) and [t for t, _ in live.shots] == [102500]
    st = {"started": 2.0, "session": 1.0}
    watch.died = 1.0
    dmwatch.fresh(st, live, watch)
    assert watch.died is None and not watch.pending


def test_the_strip_ignores_menu_and_away_clicks_and_the_thread_ends(monkeypatch) -> None:
    live, watch = dmlast.Live(), dmlate.Watch()
    dmstrip.heard({"on": False, "text": None}, live, watch, (1000, "b+", "1"))
    dmstrip.heard({"away": True, "on": True}, live, watch, (3000, "b+", "1"))
    assert not live.shots and not watch.pending
    stop, looked = threading.Event(), []
    monkeypatch.setattr(dmstrip, "late", lambda st, live, watch: looked.append(1))
    monkeypatch.setattr(dmstrip, "POST_S", 0)
    monkeypatch.setattr(stop, "wait", lambda s: stop.set())
    dmstrip.posts({}, live, watch, threading.Lock(), stop)
    assert looked == [1]


def test_the_newest_post_has_the_rounds_and_kills(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(dmqueue, "LAST", tmp_path / "last.json")
    dmqueue.note(s(1.0, 7, kills=2))
    got = json.loads(dmqueue.LAST.read_text())
    assert (got["ammo"], got["kills"]) == (7, 2)
