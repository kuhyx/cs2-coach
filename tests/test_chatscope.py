"""A reply shows only in the drill session that asked (idea 1797759620-5, review 1797759620: a peeks reply came
up in the middle of a flashes lineup). The plugin side is C#, so these read its source; the reply row itself
({"text", "session", "drill"}) is pinned by tests/test_chatlive.py."""
from __future__ import annotations

import unittest

from coach.paths import ROOT

CORE = ROOT / "plugins" / "DrillCore"


class ReplyScopeTest(unittest.TestCase):
    def test_the_poll_prints_only_this_sessions_replies(self) -> None:
        chat = (CORE / "Chat.cs").read_text()
        poll = chat[chat.index("void PollChat("):chat.index("public static List<string> Wrap")]
        self.assertIn("ReplyFor(l, Session?.Id) is not { } text) continue;", poll)
        self.assertLess(poll.index("ReplyFor("), poll.index("PrintToChat"))
        self.assertLess(poll.index("ReplyFor("), poll.index("Answered(text)"))  # no HUD line for another's reply

    def test_a_reply_of_another_session_is_dropped_one_without_a_session_is_kept(self) -> None:
        src = (CORE / "ChatScope.cs").read_text()
        rule = src[src.index("public static string? ReplyFor("):src.index("void DropStaleReplies(")]
        self.assertIn('TryGetProperty("session", out var s)', rule)
        self.assertIn("s.ValueKind == JsonValueKind.String", rule)  # null or missing: nothing says it is elsewhere
        self.assertIn("id != session) return null;", rule)
        self.assertIn('GetProperty("text")', rule)

    def test_a_session_start_drops_the_replies_of_earlier_sessions(self) -> None:
        src = (CORE / "ChatScope.cs").read_text()
        drop = src[src.index("void DropStaleReplies("):]
        self.assertIn("ReplyFor(l, Session?.Id) != null", drop)
        self.assertIn("File.AppendAllLines(f, keep)", drop)  # this session's own queued replies stay
        setup = (CORE / "Drill.cs").read_text()
        setup = setup[setup.index("void Setup("):]
        # after the session is loaded, before the plugin's own OnSession
        self.assertLess(setup.index("Session = DrillSession.Load"), setup.index("DropStaleReplies();"))
        self.assertLess(setup.index("DropStaleReplies();"), setup.index("OnSession(map);"))

    def test_chat_out_is_one_file_per_drill_folder(self) -> None:
        self.assertIn('Path.Combine(Dir, "chat_out.jsonl")', (CORE / "Chat.cs").read_text())
        self.assertIn('Path.Combine(Dir, "chat_out.jsonl")', (CORE / "ChatScope.cs").read_text())

    def test_no_hud_text_is_added(self) -> None:
        self.assertNotIn("Flash(", (CORE / "ChatScope.cs").read_text())
        self.assertNotIn("PrintToChat", (CORE / "ChatScope.cs").read_text())


if __name__ == "__main__":
    unittest.main()
