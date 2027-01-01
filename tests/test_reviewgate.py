"""coach.reviewgate: no review for a drill session that never reached its map (reviews 1797797601, 1798830540)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from coach import reviewgate as G
from coach import sessionreview as S

QUEUE = S.queue  # the real one: taken at import, before conftest's fence on it

REC = {"drill": "spray", "started": 100.0, "ended": 182.0, "rows": [], "evidence": {"seen_map": False}}


def test_too_short_or_none() -> None:
    assert G.skip(None, 60) and G.skip(REC | {"ended": 130.0, "evidence": {}}, 60)


def test_never_on_the_map_with_no_rows() -> None:
    assert G.skip(REC, 60)  # the 82 s session of review 1797797601
    assert not G.skip(REC | {"rows": [{"spot": 1}]}, 60)  # reps were played
    assert not G.skip(REC | {"evidence": {"seen_map": True}}, 60)
    assert not G.skip(REC | {"evidence": {}}, 60)  # older records without seen_map: reviewed as before
    assert not G.skip(REC | {"drill": "match"}, 60)  # a match no-show keeps its review (idea 1797685834-3)


# kuhy's trade start of 2027-01-01 (history.jsonl): never joined, the plugin's "ready" its only row
READY = {"t": 1798830536.595, "session": "1798830530-de_dust2", "map": "de_dust2", "event": "ready", "build": "bc2895bc4680"}
TRADE = {"drill": "trade", "date": "2027-01-01", "started": 1798830540.6065216, "ended": 1798830611.6, "why": "no_join",
         "evidence": {"elapsed_s": 71, "seen_map": False, "server_ready": True, "joined": False, "rejoins": 0},
         "rows": [READY]}


def test_the_ready_row_is_not_play() -> None:
    assert G.skip(TRADE, 60)
    body = G.fixed(TRADE, 60)
    assert body["review"] == {"summary": "Never joined: 71 s, server ready, 0 restarts."}
    assert (body["id"], body["drill"], body["status"]) == ("1798830540", "trade", "done")
    assert G.skip(TRADE | {"rows": [READY, READY]}, 60)  # a hot reload writes it again


@pytest.mark.parametrize("row", [{"event": "chat", "text": "hi"}, {"event": "bug"}, {"event": "skip"}, {"result": "win"}])
def test_any_other_row_still_earns_a_review(row: dict) -> None:
    rec = TRADE | {"rows": [READY, row]}
    assert not G.skip(rec, 60) and G.fixed(rec, 60) is None


def test_the_line_says_how_the_start_went() -> None:
    def line(**ev: object) -> str:
        return G.fixed(TRADE | {"evidence": TRADE["evidence"] | ev}, 60)["review"]["summary"]
    assert line(server_ready=False, rejoins=2) == "Never joined: 71 s, server not ready, 2 restarts."
    assert line(joined=True, rejoins=1) == "Left before the map: 71 s, server ready, 1 restart."
    assert line(elapsed_s=None, rejoins=None) == "Never joined: 71 s, server ready, 0 restarts."


def test_no_line_for_a_short_start_or_no_server_drill() -> None:
    assert G.fixed(TRADE | {"ended": TRADE["started"] + 53.8}, 60) is None  # his second try that day: too short
    assert G.skip(REC, 60) and G.fixed(REC, 60) is None  # a deathmatch or an old row: no "server_ready"


def test_queue_writes_the_line_and_asks_nobody(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(S, "REVIEWS", tmp_path)
    monkeypatch.setattr(S.subprocess, "run", lambda *a, **k: pytest.fail("no review unit for a start he never got into"))
    assert not QUEUE(TRADE)
    saved = json.loads((tmp_path / "1798830540.json").read_text())
    assert saved["review"]["summary"] == "Never joined: 71 s, server ready, 0 restarts."
