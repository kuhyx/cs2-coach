"""The bot e2e's chat test (coach/chatprobe.py): the test bot says a probe line, exactly one drill takes it, the
watcher asks Claude once and the reply is printed once (kuhy, 2026-12-20: "I WANT EXACTLY ONE ALWAYS")."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from coach import chatprobe, drillswitch, drillchat, peekserver, serverdrills, testserver
from coach import practice as P
from coach.paths import ROOT

REPO = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("peekserver_e2e_probe", REPO / "tools" / "peekserver" / "e2e.py")
E2E = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(E2E)

SID = "s1"


class Box(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.console = self.tmp / "console.log"
        for target, name, value in [
            (serverdrills, "folder", lambda d: self.tmp / serverdrills.DRILLS[d].plugin.lower()),
            (peekserver, "console_log", lambda: self.console),
        ]:
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        for d in serverdrills.DRILLS:
            serverdrills.folder(d).mkdir(exist_ok=True)
        self.folder = serverdrills.folder("peeks")

    def take(self, folder: Path, text: str, session: str | None = SID) -> None:
        """What a plugin does with a line it took."""
        with (folder / "chat_in.jsonl").open("a") as f:
            f.write(json.dumps({"t": time.time(), "text": text, "session": session, "map": "de_dust2"}) + "\n")
        with self.console.open("a") as f:
            f.write(f"PeekReplay test: chat: {text}\n")

    def printed(self) -> None:
        """PollChat: every queued reply into the console."""
        for out in self.tmp.glob("*/chat_out.jsonl"):
            with self.console.open("a") as f:
                f.writelines(f"x test: chat reply: {json.loads(ln)['text']}\n" for ln in out.read_text().splitlines())
                f.writelines(f"x test: switched off: {n}\n" for n in drillswitch.off(out.parent))


class RunTest(Box):
    def test_both_lines_said_taken_answered_once_and_all_checks_pass(self) -> None:
        said: list[str] = []
        a: dict = {"server": SID}
        one, none = chatprobe.lines(SID)
        probe = self.folder / "chat_probe"
        step = lambda at: chatprobe.step("peeks", a, self.tmp, said.append, now=lambda: at)
        step(0.0)
        self.assertEqual(probe.read_text(), one + "\n")
        probe.unlink()
        step(1.0)  # not taken yet: wait
        self.assertFalse(probe.exists())
        self.take(self.folder, one)
        step(2.0)
        self.assertEqual(probe.read_text(), none + "\n")
        self.take(serverdrills.folder("xhair"), none, None)
        step(3.0)
        self.assertEqual(probe.read_text(), chatprobe.WORDLESS + "\n")
        probe.unlink()
        rows = ({"event": "chat", "text": chatprobe.WORDLESS}, {"result": "won"}, {"result": "lost"})
        (self.folder / "results.jsonl").write_text("".join(json.dumps({"session": SID, **r}) + "\n" for r in rows))
        step(3.5)
        a["chat"]["watcher"].join()
        self.printed()
        self.assertEqual(a["chat"]["asked"], [1, 1])
        with mock.patch.object(drillchat, "run_once") as again:
            step(4.0)  # done: nothing more
        again.assert_not_called()
        res = chatprobe.checks("peeks", a)
        self.assertEqual(len(res), 12)
        self.assertEqual([n for n, ok in res if not ok], [])
        self.assertFalse(probe.exists())
        self.assertEqual(len(said), 3)
        self.assertIn("taken by 1 plugin(s) in 2.0 s: peekreplay", said[0])
        # the watcher's log is the run's, never his data/chat.jsonl
        self.assertEqual(len((self.tmp / "chat.jsonl").read_text().splitlines()), 2)

    def test_two_takers_or_none_fail(self) -> None:
        said: list[str] = []
        a: dict = {"server": SID}
        one, _none = chatprobe.lines(SID)
        chatprobe.step("peeks", a, self.tmp, said.append, now=lambda: 0.0)
        self.take(self.folder, one)
        self.take(serverdrills.folder("xhair"), one)  # a second Claude
        chatprobe.step("peeks", a, self.tmp, said.append, now=lambda: 1.0)
        chatprobe.step("peeks", a, self.tmp, said.append, now=lambda: 1.0 + chatprobe.WAIT_S)  # nobody took it
        self.assertIn("taken by 0 plugin(s)", said[-1])
        self.assertIn(": none", said[-1])
        res = dict(chatprobe.checks("peeks", a))
        self.assertFalse(res["his chat line, with a session: taken by exactly one drill, the session's"])
        self.assertFalse(res["his chat line, with a session: acknowledged once"])
        self.assertFalse(res["his chat line, no session's way: taken by exactly one drill, not none"])

    def test_the_watcher_stub_answers_other_lines_too(self) -> None:
        self.take(self.folder, "something else")
        self.assertEqual(chatprobe.watched(SID, self.tmp), [0, 0])
        self.assertIn("another line", (self.folder / "chat_out.jsonl").read_text())

    def test_each_line_is_asked_about_once_with_the_earlier_one_in_the_talk(self) -> None:
        rows = [{"t": time.time() + i * 9, "text": x, "session": SID, "map": "de_dust2"} for i, x in enumerate(chatprobe.lines(SID))]
        (self.folder / "chat_in.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.assertEqual(chatprobe.watched(SID, self.tmp), [1, 1])  # was [2, 0]: the 2nd prompt quotes the 1st line

    def test_no_server_and_no_console(self) -> None:
        a: dict = {"server": None}
        chatprobe.step("peeks", a, self.tmp)
        self.assertFalse((self.folder / "chat_probe").exists())
        res = chatprobe.checks("peeks", a)
        self.assertEqual([ok for _, ok in res], [False])
        self.assertEqual([ok for _, ok in chatprobe.checks("peeks", {"server": SID})], [False] * 12)


class FreshenTest(Box):
    def test_the_other_live_plugins_into_the_slot_and_their_stamps_go(self) -> None:
        live, home = self.tmp / "live", self.tmp / "home"
        for name in ("PeekReplay", "XhairReplay"):
            (live / chatprobe.PLUGINS / name).mkdir(parents=True)
            (live / chatprobe.PLUGINS / name / f"{name}.dll").write_text("live")
        dst = home / testserver.FIRST.tree / chatprobe.PLUGINS
        (dst / "PeekReplay").mkdir(parents=True)
        (dst / "PeekReplay" / "PeekReplay.dll").write_text("built")
        (home / "versions").mkdir()
        stamps = [home / "versions" / f"plugin-{testserver.FIRST.name}-{n}" for n in ("PeekReplay", "XhairReplay")]
        for s in stamps:
            s.write_text("x")
        with mock.patch.object(testserver, "live", return_value=live), \
                mock.patch.object(serverdrills, "server_home", return_value=home):
            for tree in (live, testserver.root(testserver.FIRST)):
                for f in ("peekreplay/chat_in.jsonl", "strafeflow/chat_out.jsonl", "strafeflow/chat_probe",
                          "strafeflow/results.jsonl"):
                    (tree / "game" / "csgo" / f).parent.mkdir(parents=True, exist_ok=True)
                    (tree / "game" / "csgo" / f).write_text("x")
            chatprobe.freshen(testserver.FIRST, "PeekReplay")
            # the last run's chat lines are gone from the test server only: his live chat is never touched
            left = [sorted(p.name for p in (t / "game" / "csgo").glob("*/*") if p.is_file())
                    for t in (live, testserver.root(testserver.FIRST))]
        self.assertEqual(left, [["chat_in.jsonl", "chat_out.jsonl", "chat_probe", "results.jsonl"], ["results.jsonl"]])
        self.assertEqual((dst / "XhairReplay" / "XhairReplay.dll").read_text(), "live")
        self.assertEqual((dst / "PeekReplay" / "PeekReplay.dll").read_text(), "built")  # the one under test stays
        self.assertEqual([s.exists() for s in stamps], [True, False])


class PlayTest(Box):
    def test_the_play_loop_steps_the_probe_only_with_a_tmp(self) -> None:
        a = {"server": SID, "map": "de_dust2", "how": "e2e"}
        for tmp, calls in ((None, 0), (self.tmp, 1)):
            active = mock.Mock(exists=mock.Mock(side_effect=[True, False]))
            with mock.patch.object(P, "start", return_value=dict(a)), mock.patch.object(P, "ACTIVE", active), \
                    mock.patch.object(P, "on_gsi"), mock.patch.object(P, "tick"), \
                    mock.patch.object(E2E, "hot_reload", return_value=None), mock.patch.object(E2E.time, "sleep"), \
                    mock.patch.object(E2E.chatprobe, "step") as step:
                E2E.play("peeks", 60, say=lambda s: None, tmp=tmp)
            self.assertEqual(step.call_count, calls)


class PluginTest(unittest.TestCase):
    def test_the_plugin_says_the_probe_only_in_a_self_test(self) -> None:
        src = (ROOT / "plugins" / "DrillCore" / "Chat.cs").read_text()
        self.assertIn(f'Probe = "{chatprobe.PROBE}", ProbeNoSession = "{chatprobe.NOSESSION}"', src)
        probed = src[src.index("void Probed()"):src.index("void PollChat()")]
        self.assertIn('Path.Combine(Dir, "chat_probe")', probed)
        self.assertIn("if (!Test ||", probed)
        self.assertIn("me.ExecuteClientCommandFromServer(", probed)
        self.assertIn("Probed();", src[src.index("void PollChat()"):])

    def test_a_probe_reply_stays_off_the_hud(self) -> None:
        src = (ROOT / "plugins" / "DrillCore" / "Chat.cs").read_text()
        self.assertIn(f'ProbeReply = "{chatprobe.REPLY}";', src)
        self.assertIn("if (!text.StartsWith(ProbeReply)) Answered(text);", src)
        self.assertTrue(chatprobe.reply("s1", 0).startswith(chatprobe.REPLY))


if __name__ == "__main__":
    unittest.main()
