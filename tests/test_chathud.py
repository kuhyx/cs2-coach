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
    return src[src.index("void Take("):src.index("void PollChat(")]


class ChatOnceTest(unittest.TestCase):
    def test_exactly_one_drill_takes_his_line(self) -> None:
        src = (CORE / "Chat.cs").read_text()
        heard = src[src.index("HookResult Said("):src.index("string ClaimFile")]
        # the drill with a session claims at once, the others a frame later: a line with no session loaded still
        # gets one answer (bc91981 dropped those), never 9
        self.assertIn("if (Session != null && !wait) Take(p, key, text);", heard)
        self.assertIn("else Server.NextFrame(() => Take(p, key, text));", heard)
        self.assertNotIn("PrintToChat", heard)
        # a bot's chat is no one's, but the e2e's probe and its line with no words (coach.chatprobe); only the
        # probe may skip the session's turn
        self.assertIn("if (p.IsBot && !text.StartsWith(Probe, StringComparison.Ordinal) && !(Test && !ChatWords.Has(text))) return",
                      heard)
        self.assertIn("var wait = p.IsBot && text.EndsWith(ProbeNoSession", heard)
        self.assertIn('Path.GetDirectoryName(Dir)!, "chat_claim"', src)  # one file beside every drill's folder
        body = said()
        guard = body.index("!Claim(ClaimFile, key)) return;")
        # no row, no chat_in line and no ack before the session check
        self.assertLess(guard, body.index("Row("))
        self.assertLess(guard, body.index("chat_in.jsonl"))
        self.assertLess(guard, body.index("PrintToChat"))
        self.assertEqual(body.count("PrintToChat"), 1)  # none for a message with no words

    def test_thinking_after_the_ack_and_the_answer_on_the_hud(self) -> None:
        body = said()
        self.assertLess(body.index("PrintToChat"), body.index("Asked();"))
        self.assertIn("if (!p.IsBot) Asked();", body)  # a probe holds no rep
        self.assertIn("if (!p.IsBot) Chatted();", body)  # nor voids one
        chat = (CORE / "Chat.cs").read_text()
        poll = chat[chat.index("void PollChat("):]
        self.assertIn("Answered(text);", poll)
        turn = (CORE / "ChatTurn.cs").read_text()
        self.assertIn('"Claude: thinking…"', turn)
        self.assertIn("AnswerS = 6f", turn)
        self.assertIn("AnswerChars = 110", (CORE / "ChatHud.cs").read_text())

    def test_a_move_ends_thinking_and_an_answer_waits_for_a_pause(self) -> None:
        turn = (CORE / "ChatTurn.cs").read_text()
        # thinking goes once he has moved, an answer once a rep runs; it comes again unless he could read it
        self.assertIn("if (now < Until && (Line == Thinking ? !held : rep))", turn)
        self.assertIn("if (Line != Thinking && now - At < ReadS) _owed = Line;", turn)
        self.assertIn("if (rep || _owed is not { } answer) return changed;", turn)
        core = (CORE / "ChatHud.cs").read_text()
        tick = core[core.index("void ChatTick()"):core.index("void ChatMove()")]
        self.assertLess(tick.index("ChatMove();"), tick.index("_chat.Tick("))
        self.assertIn("Draw();", tick)
        self.assertIn("bool ChatRep() => !_chatHold && InRep();", core)

    def test_every_drill_says_when_a_rep_runs(self) -> None:
        for folder in CORE.parent.iterdir():
            if folder == CORE or not (folder / f"{folder.name}.cs").is_file():
                continue
            src = (folder / f"{folder.name}.cs").read_text()
            self.assertIn("InRep = () => _phase is Phase.", src, folder.name)


class BudgetTest(unittest.TestCase):
    def test_the_chat_borrows_the_result_line(self) -> None:
        # one composition: the chat line or the flash (the newer wins), never both stacked
        hud = (CORE / "Hud.cs").read_text()
        self.assertIn('var flash = Server.CurrentTime < _flashUntil ? _flash : "";', hud)
        self.assertIn("WithChat(OneSentence && flash != \"\" ? \"\" : Own(HudBody()), flash)", hud)
        self.assertNotIn('_flash + "\\n"', hud)
        core = (CORE / "ChatHud.cs").read_text()
        self.assertIn("_flashAt >= _chat.At", core)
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
