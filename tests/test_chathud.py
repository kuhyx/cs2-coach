"""His chat to Claude (idea 1797757861-1, review 1797757861: "got it" printed 6 times for one "test",
the answer lost in fading chat while reps ran): only the drill with a session answers, the HUD's
result line shows Claude thinking and then the answer's start, and the next rep waits for a move."""
from __future__ import annotations

import re
import unittest

from coach.paths import ROOT

CORE = ROOT / "plugins" / "DrillCore"


def said() -> str:
    src = (CORE / "Chat.cs").read_text()
    return src[src.index("HookResult Said("):src.index("void PollChat(")]


class ChatOnceTest(unittest.TestCase):
    def test_only_the_drill_with_a_session_answers(self) -> None:
        body = said()
        guard = body.index("Session == null) return HookResult.Continue;")
        # no row, no chat_in line and no ack before the session check
        self.assertLess(guard, body.index("Row("))
        self.assertLess(guard, body.index("chat_in.jsonl"))
        self.assertLess(guard, body.index("PrintToChat"))
        self.assertEqual(body.count("PrintToChat"), 1)

    def test_thinking_after_the_ack_and_the_answer_on_the_hud(self) -> None:
        body = said()
        self.assertLess(body.index("PrintToChat"), body.index("Asked();"))
        chat = (CORE / "Chat.cs").read_text()
        poll = chat[chat.index("void PollChat("):]
        self.assertIn("Answered(text);", poll)
        hud = (CORE / "ChatHud.cs").read_text()
        self.assertIn('"Claude: thinking…"', hud)
        self.assertIn("AnswerS = 6f", hud)
        self.assertIn("AnswerChars = 110", hud)


class BudgetTest(unittest.TestCase):
    def test_the_chat_borrows_the_result_line(self) -> None:
        # one composition: the chat line or the flash (the newer wins), never both stacked
        hud = (CORE / "Hud.cs").read_text()
        self.assertIn("WithChat(HudBody(), Server.CurrentTime < _flashUntil ? _flash : \"\")", hud)
        self.assertNotIn('_flash + "\\n"', hud)
        core = (CORE / "ChatHud.cs").read_text()
        self.assertIn("_flashAt >= _chatAt", core)
        self.assertIn("body = ChatWait;", core)  # the wait replaces the instruction line

    def test_xhair_rep_waits_for_a_move(self) -> None:
        src = (ROOT / "plugins" / "XhairReplay" / "XhairReplay.cs").read_text()
        start = src[src.index("void StartRep()"):src.index("void Later(")]
        self.assertLess(start.index("_d.ChatHeld(StartRep)"), start.index("Game.Place(me"))
        core = (CORE / "ChatHud.cs").read_text()
        moves = re.search(r"Moves = (.+);", core)
        assert moves is not None
        self.assertEqual(set(re.findall(r"PlayerButtons\.(\w+)", moves.group(1))),
                         {"Forward", "Back", "Moveleft", "Moveright"})
        self.assertIn("RegisterListener<Listeners.OnTick>(ChatTick)", (CORE / "Chat.cs").read_text())


if __name__ == "__main__":
    unittest.main()
