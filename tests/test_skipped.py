"""coach.skipped: the persistent list of spots he skipped with !skip, and the session body without them."""
import json
from pathlib import Path

from coach import skipped


def spot(label: str, x: float = 0.0) -> dict:
    return {"map": "de_mirage", "round": 3, "label": label, "me": {"pos": [x, 0, 0]}}


def line(key: str, t: float = 1.0, mp: str = "de_mirage") -> str:
    return json.dumps({"t": t, "session": "s", "map": mp, "index": 0, "label": "x", "key": key, "reason": "bot runs"}) + "\n"


def test_keys_are_stable_and_tell_spots_apart():
    a, b = spot("A"), spot("A", 5.0)
    assert skipped.keys([a, b]) == skipped.keys([dict(a), dict(b)])
    assert len(set(skipped.keys([a, b]))) == 2
    assert skipped.keys(["not a dict"]) == skipped.keys([{}])


def test_keys_hold_through_a_new_gun_label_or_helmet():
    a = spot("A")
    assert skipped.keys([a]) == skipped.keys([a | {"label": "New callout", "me": {"pos": [0.0, 0, 0], "helmet": False}, "killer": {"weapon": "x"}}])
    assert skipped.keys([{"id": "smoke-1", "pos": [1, 2, 3]}]) == skipped.keys([{"id": "smoke-1", "pos": [1, 2, 4]}])
    assert skipped.keys([{"label": "x"}]) != skipped.keys([{"label": "y"}])


def test_ingest_copies_each_line_once(tmp_path):
    (tmp_path / "skipped.jsonl").write_text(line("k1") + "not json\n" + line("k2", 2.0))
    assert [r["key"] for r in skipped.ingest(tmp_path, "PeekReplay")] == ["k1", "k2"]
    assert skipped.ingest(tmp_path, "PeekReplay") == []
    assert {r["key"] for r in skipped.rows()} == {"k1", "k2"}
    assert skipped.ingest(tmp_path / "none", "PeekReplay") == []


def test_take_moves_a_crashed_sessions_start_spot(tmp_path):
    (tmp_path / "skipped.jsonl").write_text(line("k1") + line("k2", 2.0, "de_inferno"))  # both index 0
    assert skipped.take(tmp_path, "PeekReplay", "de_mirage", {"start_spot": 3, "laps": 1}) == {"start_spot": 2, "laps": 1}
    assert skipped.take(tmp_path, "PeekReplay", "de_mirage", {"start_spot": 3}) == {"start_spot": 3}  # taken already
    assert skipped.take(tmp_path, "TradeDrill", "de_mirage", {}) == {}


def test_rows_of_nothing_and_of_junk(tmp_path):
    assert skipped.rows(tmp_path / "no.jsonl") == []
    (tmp_path / "j.jsonl").write_text("[1]\n{}\n")
    assert skipped.rows(tmp_path / "j.jsonl") == [{}]


def skip(tmp_path, plugin: str, *spots: dict) -> None:
    (tmp_path / "skipped.jsonl").write_text("".join(line(k, float(i)) for i, k in enumerate(skipped.keys(list(spots)))))
    skipped.ingest(tmp_path, plugin)


def test_read_leaves_them_out_of_his_own_files_only(tmp_path, monkeypatch):
    spots = [spot("A"), spot("B", 1.0)]
    skip(tmp_path, "PeekReplay", spots[0])
    (tmp_path / "data").mkdir()
    for f in (own := tmp_path / "data" / "r.json", staged := tmp_path / "r.json"):
        f.write_text(json.dumps(spots))
    monkeypatch.setattr(skipped.paths, "ROOT", tmp_path)
    assert skipped.read("PeekReplay", "de_mirage", own) == spots[1:]
    assert skipped.read("PeekReplay", "de_nuke", own) == skipped.read("PeekReplay", "de_mirage", staged) == spots


def test_drop_takes_skipped_spots_out(tmp_path):
    spots = [spot("A"), spot("B", 1.0), spot("C", 2.0)]
    ks = skipped.keys(spots)
    skip(tmp_path, "PeekReplay", spots[1])
    body = skipped.drop("PeekReplay", "de_mirage", {"spots": spots, "wins": 2})
    assert body == {"spots": [spots[0], spots[2]], "wins": 2, "keys": [ks[0], ks[2]]}
    assert skipped.drop("PeekReplay", "de_mirage", {"spots": spots}, test=True)["spots"][::3] == [spots[0], spots[2]]  # all of them
    assert skipped.drop("PeekReplay", "de_nuke", {"spots": spots})["keys"] == ks
    assert skipped.drop("TradeDrill", "de_mirage", {"spots": spots})["keys"] == ks
    assert skipped.drop("PeekReplay", "de_mirage", {"level": 0}) == {"level": 0}


def test_drop_names_the_spares_and_keeps_a_crashed_plans_order(tmp_path):
    a, b, c, d = ({"id": i} for i in "abcd")
    ks = skipped.keys([a, b, c, d])
    skip(tmp_path, "NadeDrill", b, c)
    body = {"spots": [a, b], "spares": [c], "previews": [d]}
    assert skipped.drop("NadeDrill", "de_mirage", body) == {"spots": [a], "spares": [], "previews": [d], "keys": [ks[0], ks[3]]}
    held = body | {"resume_of": "s"}
    assert skipped.drop("NadeDrill", "de_mirage", held) == held | {"keys": ks, "gone": [1, 2]}


def test_drop_never_empties_a_list(tmp_path):
    spots = [spot("A")]
    skip(tmp_path, "TimingsDrill", *spots)
    assert skipped.drop("TimingsDrill", "de_mirage", {"routes": spots})["routes"] == spots


def test_flows_next_cue_waits_for_the_skipped_text():
    """The flow e2e, 2026-12-22: the next cue came 1 s after the skip, under the 2 s "SKIPPED" flash, so its STOP was not seen."""
    plugins = Path(__file__).parents[1] / "plugins"
    assert 'SKIPPED FOR GOOD", SkippedS);' in (plugins / "DrillCore/Skip.cs").read_text()
    assert "Rest(Server.CurrentTime + Drill<Session>.SkippedS)" in (plugins / "StrafeFlow/StrafeFlow.Skip.cs").read_text()


def test_a_self_test_gets_one_more_spot_its_bot_skips():
    spots = [spot("A") | {"probes": [1], "decoy": {}}, spot("B", 1.0)]
    body = skipped.drop("PeekReplay", "de_mirage", {"spots": spots, "spares": [spot("S", 3.0)]}, test=True)
    a, me, b = body["spots"]
    assert (a, b) == tuple(spots)  # before the last one: the session goes on after the skip
    assert me["label"] == "A" + skipped.SKIP_ME and not {"probes", "decoy"} & set(me) and me["me"] == a["me"]
    assert len(set(body["keys"])) == 4  # its key is its own: a skip drops no other spot
    assert skipped.drop("NadeDrill", "de_mirage", {"spots": spots}, test=True)["spots"][:2] == spots  # nades: last
    assert skipped.drop("TimingsDrill", "de_mirage", {"routes": spots}, test=True)["routes"][1]["id"] == "e2e-skip"
    assert skipped.drop("StrafeFlow", "de_mirage", {"stops": 3}, test=True) == {"stops": 3}


def test_the_plugins_look_for_the_same_label():
    cs = (Path(__file__).parents[1] / "plugins" / "DrillCore" / "Skip.cs").read_text()
    assert f'SkipMe = "{skipped.SKIP_ME}"' in cs


def test_the_crosshair_lap_always_draws_the_spot_to_skip():
    """The xhair e2e, 2026-12-23: the lap draws 5 of its now 6 spots, so 1 run in 6 had no !skip and failed its 3 checks."""
    xhair = Path(__file__).parents[1] / "plugins" / "XhairReplay"
    lap, tally = (xhair / "TestLap.cs").read_text(), (xhair / "Tally.cs").read_text()
    assert "_queue.Add(skipMe);" in lap and lap.index("_queue.Add(skipMe);") < lap.index("_drawn = _queue.ToList();")
    assert "IsSkipMe(x.Label)" in tally and "_gone.Contains, _skipMe)" in tally
