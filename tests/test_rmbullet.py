"""coach.rmlength.bullet_times: a short spray keeps the bullet time (idea 1798655993-1). AK is his AK-47 block of
2026-12-30, 19:56 to 20:02, as hits/fired:hold in 1/100 s; the board read 75% in the stills."""
from __future__ import annotations

from coach import rmladder as R
from coach import rmlength

AK = """
23/30:417 23/28:402 23/26:382 26/26:378 23/24:348 21/22:323 20/20:297 18/18:274 15/16:244 14/14:216 10/12:175
10/10:158 8/8:130 8/8:136 8/8:135 6/6:111 4/4:88 6/6:109 8/8:131 8/8:129 9/10:157 10/10:163 12/12:191 11/12:187
12/12:192 14/14:211 13/14:204 14/14:211 15/14:211 14/14:208 14/14:210 14/14:207 13/14:214 14/14:216 15/14:210
14/14:212 14/14:218 15/14:216 13/14:215 14/14:210 14/14:210 14/14:210 14/14:208 14/14:211 14/14:208 13/14:190
14/14:197 15/14:215 14/14:207 14/14:199 15/16:237 15/16:224 14/16:226 16/16:233 15/16:237 15/16:230 15/16:235
15/16:235 15/16:232 14/16:241 16/16:243 15/16:246 15/16:242 16/16:236 16/16:232 17/18:260 18/18:263 18/18:264
19/20:280 19/20:291 18/20:285 19/20:286 19/20:296 20/20:294 19/20:290 19/20:292 18/20:282 19/20:281 19/20:297
19/20:293 19/20:281 20/20:292 20/20:290 20/20:286 19/20:293 20/20:286 20/20:291 19/20:294 20/20:290 20/20:292
18/20:291 20/20:289 20/20:281
"""
GUN = [[0.0, "weapon_ak47"]]


def read(sprays: list[tuple[int, int, float, int | None]], guns_t: list = GUN) -> list[dict]:
    """R.rows of (hit, fired, hold, the shots at the board before it; None: no SESS), after one click there."""
    lines, hs, sess = [(0.0, "| Hits/Fired: 0/1 | SESS: 0/1")], [], 1
    for i, (hit, of, hold, off) in enumerate(sprays, 1):
        t = 10.0 * i
        sess += of + (off or 0)
        lines.append((t, f"| Hits/Fired: {hit}/{of}" + ("" if off is None else f" | SESS: 0/{sess}")))
        hs.append((t - 0.5 - hold, t - 0.5))
    return R.rows(lines, hs, guns_t)[1:]


def test_his_short_ak_sprays_all_read_75() -> None:
    sprays, length = [], 30
    for i, x in enumerate(AK.split()):
        hit, rest = x.split("/")
        fired, hold = (int(v) for v in rest.split(":"))
        sprays.append((int(hit), fired, hold / 100, abs(fired - length) // 2 if i else 3))  # one shot for 2 bullets
        length = fired
    rs = [r for r in read(sprays) if r["of"] >= R.TAP]
    assert len(rs) == 92 and {r["bt"] for r in rs} == {75}
    assert sum(R.bullet_time(r["of"], "ak47", r["hold_s"]) == 50 for r in rs) == 21  # the hold alone


def test_with_no_full_magazine_the_late_release_comes_off() -> None:
    assert [r["bt"] for r in read([(14, 14, 2.15, 0), (10, 10, 1.55, 0), (5, 5, 0.33, 0)])] == [75, 75, 100]
    assert rmlength.LATE_S == 0.35  # the last: no longer than LATE_S, read as it is


def test_a_board_shot_the_length_does_not_explain_ends_the_copy() -> None:
    full, short = (30, 30, 5.8, 0), (14, 14, 2.15, 0)  # 50% over the whole magazine
    assert [r["bt"] for r in read([full, (14, 14, 2.15, 8), short])] == [50, 50, 50]  # 8 shots: the 8 length presses
    assert [r["bt"] for r in read([full, (14, 14, 2.15, 9), short])] == [50, 75, 75]  # a ninth: another button
    assert [r["bt"] for r in read([full, (30, 30, 3.9, 1), short])] == [50, 75, 75]  # and the new one is copied
    assert [r["bt"] for r in read([full, (30, 30, 5.8, None), short])] == [50, 50, 50]
    assert [r["bt"] for r in read([full, (14, 14, 2.15, None)])] == [50, 75]  # no SESS: no telling


def test_a_new_map_load_ends_the_copy() -> None:
    lines = [(10.0, "| Hits/Fired: 30/30 | SESS: 0/90"), (20.0, "| Hits/Fired: 14/14 | SESS: 0/14")]
    rs = R.rows(lines, [(3.7, 9.5), (17.35, 19.5)], GUN)
    assert [(r["off"], r["bt"]) for r in rs] == [(None, 50), (0, 75)]


def test_each_gun_its_own_magazine() -> None:
    guns = [[0.0, "weapon_ak47"], [15.0, "weapon_m4a1_silencer"], [35.0, "weapon_deagle"]]
    rs = read([(30, 30, 5.8, 0), (20, 20, 3.8, 0), (14, 14, 2.15, 0), (7, 7, 1.2, 0)], guns)
    assert [r["bt"] for r in rs] == [50, 50, 50, 50]  # not the AK's 50 copied: the M4A1-S's own, the deagle as read
    rs = read([(30, 30, 5.8, 0), (10, 10, 1.55, 0)], [[0.0, "weapon_ak47"], [15.0, "weapon_m4a1"]])
    assert rs[1]["bt"] == 75  # no full M4A4 magazine yet
