"""coach.matchvalve: a match row says who opened it and whether Valve lists it, the practice review counts
only listed ones as matches, and the session review is told which kind of game it judges (idea 1798138088-3)."""
from __future__ import annotations

import json
import os
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

import pytest
import test_practice  # its fixtures; a module import, so its tests are not collected twice here

from coach import gamecredit as G
from coach import history, review, reviewhistory
from coach import ledger as L
from coach import matchfetch as M
from coach import matchvalve as V
from coach import practice as P
from coach import sessionreview as S

T = datetime(2026, 12, 15, 21, 5).timestamp()  # a Valve matchtime
LAG = G.VOID_AFTER
SPAN = [(T, T + 33 * 60)]


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "hmac.key").write_bytes(b"k\n")
    monkeypatch.setattr(L, "KEY_FILE", tmp_path / "hmac.key")
    monkeypatch.setattr(G, "MATCHES", tmp_path / "matches")
    (tmp_path / "matches").mkdir()
    return tmp_path


def row(start: float = T, mins: float = 30, wins: list | None = None, **kw: object) -> dict:
    ev = {"active_min": 0, "seen_map": True} | ({"wins": wins} if wins is not None else {})
    return {"drill": "match", "date": "2026-12-15", "started": start, "ended": start + mins * 60, "why": "dropped",
            "evidence": ev, "rows": []} | kw


def save(*rows: dict) -> None:
    history.HISTORY.write_text("".join(json.dumps(r) + "\n" for r in rows))


def seen(at: float, oldest: float = 0) -> dict:
    return {"at": at, "oldest": oldest}


# ---- who opened it

@pytest.mark.parametrize(("active", "says"), [
    ({"auto": True, "how": "auto"}, (True, "auto")),
    ({"how": "steam"}, (False, "steam")),  # a ▶ match: "auto" is said, not left out
    ({}, (False, None))])
def test_a_match_row_keeps_who_opened_it(tmp_path: Path, active: dict, says: tuple) -> None:
    p = tmp_path / "active.json"
    p.write_text(json.dumps({"drill": "match", "started": T} | active))
    r = history.record(p, "dropped", lambda a: {"seen_map": True})
    assert r and (r["auto"], r["how"]) == says and "valve" not in r
    p.write_text(json.dumps({"drill": "strafe", "started": T} | active))
    r = history.record(p, "dropped", lambda a: {})
    assert r and "auto" not in r and "how" not in r  # match rows only


# ---- whether Valve lists it

END = T + 30 * 60


@pytest.mark.parametrize(("r", "s", "says"), [
    (row(), seen(END + LAG), True),
    (row(), seen(END + LAG - 1), None),  # the list came too soon after it
    (row(), {}, None),  # no list of his yet, or every fetch failed
    (row(), seen(END + LAG, T + 60), True),  # listed is listed, however far back the list reaches
    (row(T - 7200), seen(END + LAG), False),  # nothing of Valve's then
    (row(T - 7200), seen(END + LAG, T - 60), None),  # the list does not reach back to it
    (row(T - 7200), seen(T + V.MAX_AGE_S), None),  # too old for this list to prove it was never there
    (row(T - 3600, 70, [[T - 3000, T - 60]]), seen(END + LAG), False),  # bots before the real match...
    (row(T - 3600, 70, [[T - 3000, T - 60], [T + 60, T + 300]]), seen(END + LAG), True),  # ...or he went on into it
    (row(T - 7200, wins=[]), seen(END + LAG), False),  # no time on the map kept: the whole session
    (row(why="no_queue"), seen(END + LAG), None),  # never reached a map: no game to judge
    (row(started=None), seen(END + LAG), None),
    (row(ended=True), seen(END + LAG), None),
    (row(drill="dm"), seen(END + LAG), None)])
def test_verdict(r: dict, s: dict, says: bool | None) -> None:
    assert V.verdict(r, SPAN, s, LAG) is says


def test_a_match_he_left_early_turns_true_once_valve_lists_it() -> None:
    save(row(mins=5), row(T - 7200, evidence=None), {"drill": "dm", "started": T})
    os.utime(history.HISTORY, (T, T))
    assert V.stamp([], seen(T + 40 * 60), LAG) == 2  # still played: not on the list yet
    assert [r.get("valve") for r in history.load()] == [False, False, None]
    assert V.stamp([], seen(T + 40 * 60), LAG) == 0  # nothing new: nothing written
    assert V.stamp(SPAN, seen(T + 80 * 60), LAG) == 1
    assert V.stamp([], {}, LAG) == 0  # no list: a verdict stays
    assert [r.get("valve") for r in history.load()] == [True, False, None]
    assert history.HISTORY.stat().st_mtime == T  # coach.automatch reads the last session's end off it


# ---- through settle, which must pay and void as before

def settled(world: Path, monkeypatch: pytest.MonkeyPatch, name: str) -> tuple[dict, list]:
    """One settle on a ledger of its own: a real match half paid live, a game Valve never had, one unjudged."""
    monkeypatch.setattr(L, "LEDGER", world / f"{name}.json")
    for start, mins in ((T, 20), (T - 7200, 30), (T + 9e4, 10)):
        L.add(f"drill:2026-12-15:match:{int(start)}", "credit", "2026-12-15",
              {"drill": "match", "active_min": mins, "started_at": int(start), "ended_at": int(start + mins * 60)})
    done = G.settle()
    return done, [(r["entry_id"], r["day"], r["kind"], r["amount"], r["detail"]) for r in L.signed()]


def test_stamping_moves_no_minutes(world: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (G.MATCHES / "a.json").write_text(json.dumps({"minutes": 33}))
    M.save_state({"valve": {"1": {"matchid": "1", "time": T, "demo": "a"}}, "valve_seen": seen(T + 9e4)})
    without, paid = settled(world, monkeypatch, "without")
    assert without == {"credited": {"1": 13}, "voided": [f"drill:2026-12-15:match:{int(T - 7200)}"]}
    # the paid sessions' rows, and two that paid 0 minutes: no ledger entry
    save(row(mins=20), row(T - 7200), row(T + 9e4, 10), row(T + 1500, 2), row(T - 20000, 2))
    done, rows = settled(world, monkeypatch, "with")
    assert rows == paid and done == without | {"stamped": 4}
    assert [r.get("valve") for r in history.load()] == [True, False, None, True, False]
    again, rows = settled(world, monkeypatch, "with")
    assert rows == paid and again == {"credited": {}, "voided": []}


def test_a_failed_fetch_stamps_nothing(world: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save(row())
    monkeypatch.setattr(M, "token", lambda: "t")
    monkeypatch.setattr(M, "_gc", lambda args, out: False)
    monkeypatch.setattr(M, "cs2_running", lambda: False)
    M.save_state({"pending": True, "valve_seen": seen(T - 60)})  # the last good list came before it
    M.fetch(force=True)
    assert M.load_state()["valve_seen"] == seen(T - 60)
    assert "stamped" not in G.settle() and "valve" not in history.load()[0]


# ---- the practice review

def test_the_review_counts_only_listed_matches_and_drops_no_old_one() -> None:
    hist = [row(), row(date="2026-12-16"),  # from before the stamp: not known, not "no match"
            row(valve=True, auto=True), row(valve=True, auto=False), row(valve=False, date="2026-12-17"),
            row(why="no_queue", date="2026-12-18"), {"drill": "dm"}]
    text = review.build({}, {}, hist, [], date(2026, 12, 20))
    assert text.startswith("# Practice review: 2026-12-20\n\n7 session(s) recorded")
    assert ("## Matches\n\n"
            "- 2 match(es) on Valve's list, 1 opened by the coach itself\n"
            "- 1 hosted or unlisted, not counted as a match (last 2026-12-17)\n"
            "- 2 not known yet: no Valve list judged it (last 2026-12-16)\n"
            "- 1 never reached a map (last 2026-12-18)\n\n## How you play") in text
    assert "## Matches" not in review.build({}, {}, [{"drill": "dm"}], [])
    assert V.section([row(valve=True)])[2:] == ["- 1 match(es) on Valve's list", ""]


# ---- the session review's brief

@pytest.mark.parametrize(("r", "who", "kind"), [
    (row(auto=True, how="auto", valve=True), "pressed no ▶", "real matchmaking"),
    (row(auto=False, how="steam", valve=False), "he started it", "Do not judge it as matchmaking"),
    (row(auto=True, how="auto"), "pressed no ▶", "not known yet"),
    (row(), "not recorded", "not known yet"),
    (row(why="left_cs2", auto=False), "he started it", "never reached a map")])
def test_the_brief_says_which_kind_of_game_it_was(r: dict, who: str, kind: str) -> None:
    said = reviewhistory.around(r, [r])["match_kind"]
    assert who in said and kind in said


def test_the_brief_names_it_on_the_other_matches_too() -> None:
    out = reviewhistory.around(row(), [row(), row(T - 9000, valve=False, auto=True, how="auto"), row(T + 9000)])
    assert {k: out["before"][0].get(k) for k in V.FIELDS} == {"auto": True, "how": "auto", "valve": False}
    assert set(out["after"][0]) == set(reviewhistory.KEYS)  # an old row: nothing made up
    dm = {"drill": "dm", "started": T, "how": "steam"}
    assert reviewhistory.around(dm, [dm, dm | {"started": T - 1}]) == {
        "before": [{"date": None, "why": None, "minutes": None, "evidence": None}]}


# ---- the real producers, one after the other

class IdleAutoMatchTest(unittest.TestCase):
    """Review 1798138088's session: the coach opened it, he played nothing, it paid 0 minutes."""

    def setUp(self) -> None:
        test_practice.PracticeTest.setUp(self)  # type: ignore[arg-type]  (its fixtures, not its tests)

    def test_from_the_gsi_post_to_both_reviews(self) -> None:
        for name in (None, None, "de_dust2"):  # the main menu, then a ranked map
            P.on_gsi({"provider": {"steamid": "1"}, "map": {"name": name, "mode": "competitive"} if name else {},
                      "player": {"steamid": "1"}})
        a, now = P._load_active(), time.time()
        P._save_active(a | {"started": now - 700})
        s = json.loads(P.SAMPLES.read_text().splitlines()[-1])
        P.SAMPLES.write_text("".join(json.dumps(s | {"t": now - t}) + "\n" for t in range(690, 100, -10)))
        P._tick()  # off it for 90 s: it ends
        (r,) = history.load()
        self.assertEqual((r["auto"], r["how"], r["evidence"]["active_min"]), (True, "auto", 0))
        self.assertIn("not known yet", S.brief(r, [], {})["match_kind"])
        with mock.patch.object(G, "MATCHES", self.tmp / "none"):
            M.save_state({"valve": {"1": {"matchid": "1", "time": T, "demo": ""}}, "valve_seen": seen(now + 60)})
            self.assertEqual(G.settle(), {"credited": {}, "voided": []})  # the list came too soon
            M.save_state({"valve_seen": seen(r["ended"] + LAG)})
            self.assertEqual(G.settle(), {"credited": {}, "voided": [], "stamped": 1})
        self.assertEqual(L.signed(), [])
        (r,) = history.load()
        b = S.brief(r, [], {})
        self.assertEqual((b["session"]["auto"], b["session"]["valve"]), (True, False))
        self.assertIn("Do not judge it as matchmaking", S.prompt(b))
        self.assertIn("- 1 hosted or unlisted, not counted as a match", review.build({}, {}, [r], []))
