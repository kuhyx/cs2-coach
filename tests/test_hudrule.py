"""coach.hudrule: kuhy's one-sentence HUD rule reaches every prompt that writes drill changes (kuhy, 2026-12-20:
"at most one sentence at all times in ALL DRILLS EVERYWHERE, and the font size should be MUCH BIGGER")."""
from __future__ import annotations

from pathlib import Path

from coach import hudrule, ideas, reviewplan, roundreview, sessionreview


def test_the_rule_in_his_words() -> None:
    s = hudrule.SENTENCE
    assert "at most one sentence at all times in ALL DRILLS EVERYWHERE" in s and "MUCH BIGGER" in s
    assert "ONE short sentence" in s and "BigHud + OneSentence" in s and "Drill.Console" in s
    assert "instruction line" not in s and "one result line" not in s  # the 2026-12-18 budget is gone


def test_every_drill_change_prompt_carries_it() -> None:
    assert ideas.HUD == hudrule.SENTENCE and hudrule.SENTENCE in ideas.body(3)
    for p in (sessionreview.prompt({}), roundreview.prompt({}), reviewplan.prompt({})):
        assert hudrule.SENTENCE in p and "one instruction line" not in p
    assert len(sessionreview.prompt({}).encode()) < sessionreview.LIMIT // 4  # room left under 15 KB for the session


def test_claude_md_has_it_and_not_the_old_budget() -> None:
    text = (Path(__file__).resolve().parents[1] / "CLAUDE.md").read_text()
    assert "at most one sentence at all times in ALL DRILLS EVERYWHERE" in text and "coach/hudrule.py" in text
    assert "in game a drill shows one instruction line" not in text
