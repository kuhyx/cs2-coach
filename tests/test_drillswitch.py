"""coach.drillswitch: "spray off" in game chat, live; the names are the plugin's own."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from coach import drillswitch as D
from coach import serverdrills

PLUGINS = Path(__file__).resolve().parent.parent / "plugins"


@pytest.mark.parametrize("drill", sorted(serverdrills.DRILLS))
def test_every_name_is_asked_for_in_the_plugin_and_back(drill: str) -> None:
    src = "".join(f.read_text() for f in (PLUGINS / serverdrills.DRILLS[drill].plugin).glob("*.cs"))
    assert set(re.findall(r'_d\.On\("(\w+)"\)', src)) == set(D.names(drill))


def test_no_word_means_two_switches_and_none_is_his_rule() -> None:
    for table in D.SWITCHES.values():
        words = [w for k, (others, _) in table.items() for w in (k.replace("_", " "), *others)]
        assert len(words) == len(set(words))
        assert not {"hp", "armor", "helmet"} & set(words)


@pytest.mark.parametrize(("text", "want"), [
    ("spray off", {"spray": False}), ("SPRAY OFF!", {"spray": False}), ("turn off the spray please", {"spray": False}),
    ("spray on", {"spray": True}), ("switch slow trigger off", {"slow_trigger": False}), ("two enemies off", {"second_enemy": False}),
    ("the spray is useless drop it", {}), ("spray", {}), ("off", {}), ("spray on off", {}), ("armor off", {}),
    ("turn spray off when I win", {}), (None, {})])
def test_asked(text: object, want: dict) -> None:
    assert D.asked("peeks", text) == want
    assert D.asked("util", text) == {}


def test_put_keeps_what_was_off_and_takes_back_what_is_on(tmp_path: Path) -> None:
    assert D.off(tmp_path) == []
    assert D.put("peeks", tmp_path, {"spray": False, "armor": False, "moving": "no"}) == {"spray": False}
    assert D.put("peeks", tmp_path, {"slow_trigger": False}) == {"slow_trigger": False}
    assert D.off(tmp_path) == ["slow_trigger", "spray"]
    assert D.put("peeks", tmp_path, {"spray": True}) == {"spray": True}
    assert D.off(tmp_path) == ["slow_trigger"]
    assert D.put("peeks", tmp_path, None) == {}
    (tmp_path / D.FILE).write_text("[]")
    assert D.off(tmp_path) == []


def test_said_and_rule(tmp_path: Path) -> None:
    assert D.said({"slow_trigger": False}) == "Slow trigger off."
    assert D.said({"spray": True}) == "Spray on."
    D.put("peeks", tmp_path, {"spray": False})
    assert "Off now: spray. " in D.rule("peeks", tmp_path) and D.NEVER in D.rule("peeks", tmp_path)
    assert "no switches yet" in D.rule("util", tmp_path)
