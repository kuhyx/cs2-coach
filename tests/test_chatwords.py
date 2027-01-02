"""A chat message with no words is noted, never answered, and a reply is one line on the HUD (idea 1798457114-5)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coach import chatprobe, chatwords, drillchat, peekserver, serverdrills
from coach.paths import ROOT

CORE = ROOT / "plugins" / "DrillCore"
SID = "s1"


class RuleTest(unittest.TestCase):
    def test_a_letter_or_digit_in_any_script_is_words(self) -> None:
        for text in ("a", "ż", "Ł?", "7", "да", "煙", "\\ ok"):
            self.assertTrue(chatwords.has(text), text)
        for text in ("\\", "...", "??", ":)", "👍", " ", "", None):
            self.assertFalse(chatwords.has(text), text)

    def test_the_plugin_notes_it_before_any_ack_and_cuts_the_reply_to_one_line(self) -> None:
        src = (CORE / "Chat.cs").read_text()
        take = src[src.index("void Take("):src.index("void Probed()")]
        quiet = take[take.index("if (!ChatWords.Has(text))"):take.index("var line")]
        self.assertLess(take.index("Row("), take.index("if (!ChatWords.Has(text))"))
        self.assertIn("return;", quiet)
        for no in ("PrintToChat", "Asked()", "chat_in.jsonl"):
            self.assertNotIn(no, quiet)
        hud = (CORE / "ChatHud.cs").read_text()
        self.assertIn("ChatWords.Short(text, BigLine - who.Length)", hud)
        self.assertIn(f"BigLine = {chatwords.HUD};", hud)
        self.assertLessEqual(len(drillchat.FALLBACK.split(". ")[0]) + 1, chatwords.ROOM)


class Box(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for target, name, value in [
            (serverdrills, "folder", lambda d: self.tmp / serverdrills.DRILLS[d].plugin.lower()),
            (peekserver, "console_log", lambda: self.tmp / "console.log"),
            (drillchat, "LOG", self.tmp / "chat.jsonl"),
        ]:
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.folder = serverdrills.folder("nades")
        self.folder.mkdir()

    def add(self, name: str, *rows: dict) -> None:
        with (self.folder / name).open("a") as f:
            f.writelines(json.dumps({"session": SID, **r}) + "\n" for r in rows)


class WatcherTest(Box):
    def test_one_that_reaches_the_watcher_is_logged_once_and_never_asked(self) -> None:
        self.add("chat_in.jsonl", {"t": 100.0, "text": "\\"})
        with mock.patch.object(drillchat, "ask") as ask:
            self.assertEqual(drillchat.run_once(now=lambda: 101.0), 0)
            self.assertEqual(drillchat.pending(), [])
        ask.assert_not_called()
        row = json.loads(drillchat.LOG.read_text())
        self.assertEqual((row["reply"], row["wordless"]), (None, True))
        self.assertFalse((self.folder / "chat_out.jsonl").exists())


class ProbeTest(Box):
    def test_the_backslash_then_the_long_reply(self) -> None:
        a: dict = {"server": SID, "chat": {"sent": 2, "at": 0.0, "asked": None}}
        long = chatprobe.says("nades", SID)[3]
        self.add("chat_in.jsonl", {"t": 1.0, "text": chatprobe.lines(SID)[1]})
        chatprobe.step("nades", a, self.tmp, lambda s: None, now=lambda: 1.0)
        self.assertEqual((self.folder / "chat_probe").read_text(), "\\\n")
        self.add("results.jsonl", {"event": "chat", "text": "\\"}, {"result": "landed"}, {"result": "missed"})
        chatprobe.step("nades", a, self.tmp, lambda s: None, now=lambda: 2.0)
        self.assertEqual((self.folder / "chat_probe").read_text(), long + "\n")
        self.add("chat_in.jsonl", {"t": 9e9, "text": long})
        chatprobe.step("nades", a, self.tmp, lambda s: None, now=lambda: 3.0)
        a["chat"]["watcher"].join()
        self.assertIn(json.dumps(chatprobe.LONG_REPLY), (self.folder / "chat_out.jsonl").read_text())
        (self.tmp / "console.log").write_text(f"x: chat on the HUD: {chatprobe.LONG_HUD}\nx: chat reply: {chatprobe.LONG_REPLY}\nx: switched off: e2e\n")
        self.assertEqual([ok for _, ok in chatprobe.checks("nades", a)][8:], [True] * 6)


if __name__ == "__main__":
    unittest.main()
