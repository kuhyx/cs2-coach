"""coach.rmladder: the spray rung from Recoil Master's say lines in CS2's server log."""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

import pytest

from coach import gui_data, practice
from coach import rmladder as R
from coach import session_math as SM

T0 = time.mktime((2026, 12, 20, 15, 13, 0, 0, 0, -1))
ME = '"kuhy<0><[U:1:49383814]><CT>"'
SPRAY = json.loads((Path(__file__).parents[1] / "drills" / "drill" / "spray.json").read_text())


def line(dt: int, text: str, who: str = ME) -> str:
    return time.strftime("L %m/%d/%Y - %H:%M:%S: ", time.localtime(T0 + dt)) + f'{who} say "{text}"'


def result(dt: int, hit: int, fired: int, inner: int | None = None, sess: str = "1/2") -> list[str]:
    out = [line(dt, "-" * 20), line(dt, "[ CIRCLE TARGET ] Spray #1"),
           line(dt, f"| Hits/Fired: {hit}/{fired} ({100 * hit // fired}%) | SESS: {sess} (50%)")]
    if inner is not None:
        out += [line(dt + 1, f"| Inner/Fired: {inner}/{fired} (1%)"), line(dt + 1, f"| Outer/Fired: {hit - inner}/{fired} (1%)")]
    return out


def inputs(path: Path, holds: list[tuple[float, float]]) -> Path:
    rows = [f"# anchor unix={T0:.3f} xtime=0"]
    for a, b in holds:
        rows += [f"{int(a * 1000)},b+,1,,", f"{int(a * 1000) + 1},b+,2,,", f"{int(b * 1000)},b-,1,,"]
    with gzip.open(path, "wt") as f:
        f.write("\n".join(rows) + "\n")
    return path


def test_ladder_rungs_and_labels() -> None:
    assert R.RUNGS == 180
    assert R.rung(0) == ("ak47", True, 10, 0)
    assert R.rung(6) == ("ak47", True, 25, 0)
    assert R.rung(35) == ("ak47", False, 10, 5)
    assert R.rung(60) == ("m4a1", True, 10, 0)
    assert R.rung(179) == ("m4a1_silencer", False, 100, 5)
    assert R.label(2) == "AK-47 10% mode 3, dot 2"
    assert R.label(31) == "AK-47 10% mode 3, dot 3, impacts off, no hints"
    assert R.label(180) is None


def test_says_dedupes_files_skips_bots_and_other_lines(tmp_path: Path) -> None:
    text = "\n".join([line(0, "Spray"), line(0, "Spray"), line(5, "bot", '"Bot<3><BOT><CT>"'), line(500, "late"),
                      "L 12/20/2026 - 15:13:01: World triggered \"Round_Start\"", "junk"])
    a, b = tmp_path / "x.log", tmp_path / "x_001.log"
    a.write_text(text)
    b.write_text(line(0, "Spray") + "\n" + line(1, "one more"))
    got = R.says([a, b, tmp_path / "gone.log"], [(T0, T0 + 10)])
    assert got == [(T0, "Spray"), (T0, "Spray"), (T0 + 1, "one more")]


def test_holds_bullet_time_and_gun() -> None:
    clicks = [(0.0, "b-", "1"), (1.0, "b+", "1"), (1.5, "b+", "2"), (4.0, "b-", "1"), (5.0, "b-", "2")]
    assert R.holds(clicks) == [(1.0, 4.0)]
    assert R.bullet_time(30, "ak47", 26.2) == 10
    assert R.bullet_time(30, "m4a1", 10.7) == 25
    assert R.bullet_time(20, "m4a1_silencer", 7.8) == 25
    assert R.bullet_time(30, None, 6.15) == 50
    assert R.bullet_time(30, "ak47", 2.9) == 100
    assert R.bullet_time(30, "ak47", None) is None
    assert R.bullet_time(2, "ak47", 0.1) is None
    guns = [[10.0, "weapon_ak47"], [20.0, "weapon_m4a1_silencer"]]
    assert (R.gun_at(guns, 5), R.gun_at(guns, 15), R.gun_at(guns, 25)) == (None, "ak47", "m4a1_silencer")


def test_rows_match_holds_and_skip_taps_after_a_spray() -> None:
    lines = [(100.0, "| Hits/Fired: 31/30 (103%) | SESS: 1/1"), (101.0, "| Inner/Fired: 29/30"),
             (101.0, "| Outer/Fired: 2/30"), (104.0, "| Inner/Fired: 1/1"), (110.0, "| Hits/Fired: 0/1 (0%)"),
             (120.0, "| Hits/Fired: 20/20 (100%)"), (200.0, "| Hits/Fired: 28/30 (93%)"), (210.0, "other")]
    hs = [(73.0, 99.2), (99.9, 100.4), (109.5, 109.6), (101.0, 119.6)]
    rs = R.rows(lines, hs, [[0.0, "weapon_ak47"], [115.0, "weapon_m4a1_silencer"]])
    assert [(r["in"], r["of"], r["hold_s"], r["bt"], r["clean"]) for r in rs] == [
        (31, 30, 26.2, 10, True), (0, 1, 0.1, None, False), (20, 20, 18.6, 10, True), (28, 30, None, None, False)]
    assert (rs[0]["inner"], rs[0]["outer"], rs[1]["inner"]) == (29, 2, None)
    assert (rs[0]["gun"], rs[0]["mode"], rs[0]["size"], rs[0]["impacts"]) == ("ak47", None, None, None)
    assert R.rows([(5.0, "| Hits/Fired: 20/20")], [], [])[0]["clean"]  # no gun: a 20-round magazine


def row(gun: str | None, bt: int | None, hit: int, fired: int) -> dict:
    return {"gun": gun, "bt": bt, "in": hit, "of": fired, "clean": hit >= fired >= R.MAG.get(gun or "", 20)}


def test_walk_clears_once_per_setting() -> None:
    rs = [row("ak47", 10, 30, 30), row("ak47", 10, 30, 30),  # 0 cleared; the second is the same setting
          row("ak47", 10, 0, 1), row("ak47", 10, 29, 30), row("ak47", 25, 30, 30),  # re-armed; a miss, off-rung
          row("ak47", 10, 30, 30), row(None, None, 30, 30), row("ak47", 10, 30, 30)]  # 1 cleared
    w = R.walk(rs, {})
    assert (w["from"], w["rung"], w["cleared"], w["taps"], w["next"]) == (0, 2, 2, 1, "AK-47 10% mode 3, dot 2")
    assert (w["ladder"], w["gun"]) == ({"ak47": 2, "m4a1": 0, "m4a1_silencer": 0}, "ak47")
    assert w["best"] == "30/30"
    assert w["by"]["ak47 10%"] == {"sprays": 5, "clean": 4, "best": "30/30"}
    assert w["by"]["? ?%"]["sprays"] == 1
    assert len(w["sprays"]) == 7
    assert [x["ladder"] for x in w["sprays"]] == [True, True, True, False, True, True, True]
    w = R.walk([row("ak47", 10, 27, 30), row("ak47", 10, 29, 30), row("ak47", 10, 28, 30)], {})
    assert (w["rung"], w["best"]) == (0, "29/30")
    w = R.walk([row("m4a1_silencer", 100, 20, 20)], {"ak47": 60, "m4a1": 99, "m4a1_silencer": 59})
    assert (w["rung"], w["next"], w["best"], w["gun"]) == (180, None, None, None)
    assert R.walk([row("ak47", 10, 30, 30)], dict.fromkeys(["ak47", "m4a1", "m4a1_silencer"], 60))["rung"] == 180


def test_best_is_never_more_hits_than_bullets() -> None:
    rs = [row("ak47", 10, 30, 30), row("ak47", 10, 28, 30), row("ak47", 10, 31, 30), row("m4a1", 10, 29, 26)]
    w = R.walk(rs, {})  # the second clean one is the same setting: no clear, so the rung's best (idea 1798652118-5)
    assert (w["rung"], w["best"]) == (1, "30/30")
    assert [b["best"] for b in w["by"].values()] == ["30/30", "26/26"]
    assert (w["by"]["ak47 10%"]["clean"], w["sprays"][2]["in"]) == (2, 31)  # still clean, the row as the map printed it


def test_walk_keeps_each_gun_and_the_ladder_on_the_first_unfinished() -> None:
    rs = [row("m4a1", 10, 30, 30), row("m4a1", 25, 28, 30),  # the M4A4's own rung 0 clears; 25% is not its next one
          row("ak47", 25, 30, 30), row("ak47", 10, 30, 30), row("ak47", 25, 30, 30)]  # AK at rung 5: 10% or 25% count
    w = R.walk(rs, {"ak47": 5})
    assert (w["ladder"], w["gun"], w["from"], w["rung"]) == ({"ak47": 6, "m4a1": 1, "m4a1_silencer": 0}, "m4a1", 5, 7)
    assert [x["ladder"] for x in rs] == [True, False, True, True, False]  # the AK through 10%: its 25% waits for the M4s
    assert (w["next"], w["best"]) == ("M4A4 10% mode 3, dot 3, impacts off", None)
    w = R.walk([row("ak47", 100, 30, 30), row("m4a1", 100, 29, 30), row("m4a1", 75, 30, 30)],
               {"ak47": 59, "m4a1": 58, "m4a1_silencer": 60})
    assert (w["ladder"]["ak47"], w["gun"], w["best"]) == (60, "m4a1", "29/30")  # through: the M4A4 is next
    assert [x["ladder"] for x in w["sprays"]] == [True, True, False]
    w = R.walk([row("ak47", 50, 30, 30), row("m4a1", 50, 30, 30)], {"m4a1": 6}, any_bt=True)  # no pointer set: the gun only
    assert [x["ladder"] for x in w["sprays"]] == [True, False]


def test_one_bullet_time_on_all_three_rifles_before_the_next() -> None:
    ak, m4, m4s = guns = [g for g, _ in R.GUNS]
    for ptr, due in (((14, 12, 12), guns), ((18, 12, 12), [m4, m4s]), ((18, 18, 17), [m4s]), ((18, 18, 18), guns),
                     ((30, 29, 30), [m4]), ((60, 60, 59), [m4s]), ((60, 60, 60), [])):  # 29: 100% with hints, before 30
        cl = dict(zip(guns, ptr))
        assert (R.due(cl), R.current(cl)) == (due, due[0] if due else None)
    w = R.walk([row(ak, 50, 30, 30), row(ak, 50, 30, 30), row(m4s, 50, 20, 20), row(m4, 50, 30, 30)],
               {ak: 17, m4: 12, m4s: 12})  # the AK through 50%, then both M4s at it, in either order
    assert ([x["ladder"] for x in w["sprays"]], w["gun"]) == ([True, False, True, True], m4)


def test_start_reads_the_last_logged_rung_on_the_map() -> None:
    assert R.start(SPRAY) == 0
    sessions = [{"drill": "spray", "value": 9, "workshop": 3100869952}, {"drill": "spray", "value": 5, "workshop": None},
                {"drill": "spray", "value": 12.0, "workshop": 3100869952}, {"drill": "xhair", "value": 40, "workshop": 3100869952}]
    gui_data.save_tracker({"sessions": sessions})
    assert R.start(SPRAY) == 12
    assert R.start({"id": "spray"}) == 0


def test_score_from_logs_and_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "s.log"
    log.write_text("\n".join(result(30, 30, 30, 30) + result(40, 0, 2) + result(70, 30, 30, 28) + result(99, 1, 1)))
    monkeypatch.setattr(R, "log_files", lambda since: [log])
    ins = [inputs(tmp_path / "i.csv.gz", [(3.6, 29.8), (38.5, 39.0), (43.0, 69.7)])]
    ev = {"guns_t": [[T0, "weapon_ak47"]], "kills": 0, "need_min": 2, "seen_map": True, "ok_shots": True, "active_min": 9}
    d = SPRAY | {"score": "rungs"}
    assert SM.score(d, ins, [(T0, T0 + 100)], 100, ev) == 2
    assert (ev["log"]["rung"], ev["log"]["taps"], len(ev["log"]["sprays"])) == (2, 2, 2)
    assert ev["log"]["sprays"][1]["inner"] == 28
    assert (ev["active_min"], ev["off_ladder_min"], ev["verified"]) == (2, {}, True)  # input in minutes 0 and 1
    ev = {}
    assert SM.score(d, ins, [(T0 + 200, T0 + 300)], 100, ev) == 0 and "log" not in ev  # no spray printed: the rung he had
    assert R.score(d, ins, [], ev) is None


def test_a_board_button_hit_is_a_tap_the_map_never_logs(monkeypatch: pytest.MonkeyPatch) -> None:
    from coach import rmactive
    monkeypatch.setattr(rmactive, "samples", lambda: [{"t": T0 + 80, "activity": "menu"}, {"t": T0 + 90, "activity": "playing"}])
    rs = [row("ak47", 10, 30, 30) | {"t": T0 + 30}, row("ak47", 10, 0, 1) | {"t": T0 + 50}, row("ak47", 10, 30, 30) | {"t": T0 + 70}]
    hs = [(T0 + x, T0 + x + 0.07) for x in (40, 50, 85, 95, 300)] + [(T0 + 60, T0 + 69)]
    out = R.board(hs, rs, [(T0, T0 + 200)])  # 50: logged; 85: the Esc menu; 300: off the map; 60: a spray
    assert [(round(x["t"] - T0), x["of"]) for x in out] == [(30, 30), (40, 0), (50, 1), (70, 30), (95, 0)]
    rs = [row("ak47", 10, 30, 30) | {"t": T0 + 30}, row("ak47", 10, 30, 30) | {"t": T0 + 70}]
    assert R.walk(rs, {})["rung"] == 1  # the same setting
    assert R.walk(R.board([(T0 + 40, T0 + 40.07)], rs, [(T0, T0 + 200)]), {})["rung"] == 2


def off(*said: str) -> list[int | None]:
    return [r["off"] for r in R.rows([(10.0 * i, f"| Hits/Fired: {x}") for i, x in enumerate(said)], [], [])]


def test_off_is_the_bullets_only_sess_counted() -> None:
    assert off("29/30 (96.67%) | SESS: 29/41 (70.7%)", "30/30 (100%) | SESS: 59/71 (83%)",  # no line before; none
               "30/30 (100%) | SESS: 89/103 (86%)", "31/30 (103.33%) | SESS: 120/134 (89%)") == [None, 0, 2, 1]
    assert off("30/30 | SESS: 30/90", "30/30 | SESS: 30/31", "30/30 | SESS: 60/61") == [None, 1, 0]  # the map loaded again
    assert off("30/30 | SESS: 30/40", "27/30 (90%)", "30/30 | SESS: 60/101") == [None, None, 1]  # DUMMY TARGET: no SESS
    assert off("30/30 | SESS: 30/40", "30/30 | SESS: 30/50", "30/30 (100%)") == [None, None, None]  # fewer than printed


def test_arms_after_a_shot_at_the_board() -> None:
    full, burst, miss = row("ak47", 10, 30, 30), row("ak47", None, 3, 3), row("ak47", None, 0, 1)
    assert [R.arms(x | {"off": o}) for x in (full, burst, miss) for o in (None, 0, 1)] == [
        False, False, True, True, False, True, True, True, True]
    assert [R.arms(x) for x in (full, burst, miss, {"t": 1.0, "of": 0})] == [False, True, True, True]  # an old row, a click
    assert [R.walk([full | {"off": None}, burst | {"off": o}, full | {"off": 0}], {})["rung"] for o in (0, None)] == [1, 2]
    w = R.walk([full | {"off": 1}, full | {"off": 2}, full | {"off": 0}], {})  # two shots before it: one clear
    assert (w["rung"], w["taps"]) == (2, 3)


def test_a_shot_sess_counted_is_no_second_tap(monkeypatch: pytest.MonkeyPatch) -> None:
    from coach import rmactive
    monkeypatch.setattr(rmactive, "samples", list)
    rs = [row("ak47", 10, 30, 30) | {"t": T0 + 30 * i, "off": o} for i, o in enumerate((None, 1, 0, None), 1)]
    hs = [(T0 + x, T0 + x + 0.07) for x in (20, 50, 80, 110, 130)]  # one before each row, one after the last
    out = R.board(hs, rs, [(T0, T0 + 200)])
    assert [round(x["t"] - T0) for x in out if x["of"] == 0] == [20, 110, 130]
    assert R.walk(rs, {})["taps"] == 1


def test_his_session_of_30_dec(tmp_path: Path) -> None:
    """2026_12_30_182223.log, 18:31:26 to 18:33:43, from the AK's rung 12 (50%): he shot the board before 5 of
    these sprays (his video), and the 3/3 is a burst on the target."""
    said = ("18:31:26 29/30 1531/1575|18:31:33 30/30 1561/1605|18:31:43 30/30 1591/1636|"
            "18:31:50 26/30 1617/1666|18:32:00 30/30 1647/1698|18:32:08 30/30 1677/1728|"
            "18:32:40 30/30 1707/1759|18:32:47 29/30 1736/1789|18:32:54 28/30 1764/1819|"
            "18:32:57 7/7 1771/1826|18:33:02 3/3 1774/1829|18:33:24 30/30 1804/1860|"
            "18:33:31 30/30 1834/1890|18:33:43 30/30 1864/1921")
    log, lo = tmp_path / "s.log", time.mktime((2026, 12, 30, 18, 31, 0, 0, 0, -1))
    log.write_text("\n".join(f'L 12/30/2026 - {t}: {ME} say "| Hits/Fired: {h} (1%) | SESS: {s} (1%)"'
                             for t, h, s in (x.split() for x in said.split("|"))))
    lines = R.says([log], [(lo, lo + 180)])
    rs = R.rows(lines, [(t - 6, t) for t, _ in lines], [[lo, "weapon_ak47"]])
    assert [r["off"] for r in rs] == [None, 0, 1, 0, 2, 0, 1, 0, 0, 0, 0, 1, 0, 1]
    assert R.walk(rs, {"ak47": 12})["ladder"]["ak47"] == 18  # the first clean one and the 5
    assert R.walk([r | {"off": None} for r in rs], {"ak47": 12})["ladder"]["ak47"] == 14  # no counter: as before


def test_evidence_has_the_score_and_asks_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(R, "score", lambda d, logs, wins, ev: calls.append(ev) or 3)
    a = {"drill": "spray", "started": time.time() - 30, "date": "2026-12-20", "map": "recoil_master", "id": 3100869952}
    ev = practice.evidence(a)
    assert (ev["score"], ev["ask_score"], calls[0] is not None) == (3, False, True)
