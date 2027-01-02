"""coach.drillchat: his chat lines in a drill get Claude's reply in his chat and a note in data/chat.jsonl."""
from __future__ import annotations

import json
import subprocess
import unittest
import unittest.mock as um
from pathlib import Path
from tempfile import TemporaryDirectory

from coach import drillchat as C
from coach import chatideas, drillswitch, peekserver, serverdrills


def done(stdout: str = "", code: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], code, stdout, "")


class DrillChat(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.log = root / "chat.jsonl"
        self.drills = root / "drills.json"
        self.drills.write_text(json.dumps({"drills": [{"id": "util", "how": "Flash the bots."}]}))
        self.real_log = C.LOG
        for p, v in (("LOG", self.log), ("DRILLS", self.drills)):
            patcher = um.patch.object(C, p, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = um.patch.object(serverdrills, "folder", lambda d: root / serverdrills.DRILLS[d].plugin.lower())
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = um.patch.object(C.time, "time", return_value=200.0)  # his lines here are fresh (t 1..105)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.util = root / "utilitydrill"
        self.util.mkdir()

    def said(self, text: str, t: float = 1.0) -> dict:
        m = {"t": t, "drill": "UtilityDrill", "session": "s1", "map": "de_dust2", "text": text, "hud": "5/8 CT flash"}
        with (self.util / "chat_in.jsonl").open("a") as f:
            f.write(json.dumps(m) + "\n")
        return m

    def claude(self, result: object = "Flash the red dots.", code: int = 0):
        return um.patch.object(C.subprocess, "run", return_value=done(json.dumps({"result": result}), code))

    def test_reply_goes_to_his_chat_and_the_log(self):
        self.said("who am I supposed to flash")
        (self.util / "chat_in.jsonl").open("a").write("not json\n[1]\n\n")
        (self.util / "results.jsonl").write_text(json.dumps({"session": "s1", "spot": 5}) + "\n"
                                                 + json.dumps({"session": "s1", "event": "chat", "text": "x"}) + "\n")
        with self.claude("  Flash   the red dots.\n") as run:
            self.assertEqual(C.run_once(), 1)
        text = run.call_args[0][0][2]
        self.assertIn('"who am I supposed to flash"', text)
        self.assertIn("Flash the bots.", text)
        self.assertIn('"spot": 5', text)
        self.assertNotIn('"event": "chat"', text)
        out = [json.loads(x) for x in (self.util / "chat_out.jsonl").read_text().splitlines()]
        self.assertEqual(out, [{"text": "Flash the red dots.", "session": "s1", "drill": "util"}])
        log = [json.loads(x) for x in self.log.read_text().splitlines()]
        self.assertEqual((log[0]["text"], log[0]["reply"], log[0]["drill"]), ("who am I supposed to flash", "Flash the red dots.", "util"))
        with self.claude() as run:
            self.assertEqual(C.run_once(), 0)   # answered once only
        run.assert_not_called()

    def test_one_line_passed_on_by_every_plugin_is_answered_once(self):
        other = self.util.parent / "peekreplay"
        other.mkdir()
        # the last: the same words 5 s on, a new line
        waiting = [("util", self.util, {"t": 100.0, "text": "hi", "session": None}),
                   ("peeks", other, {"t": 100.03, "text": "hi", "session": "s9"}),
                   ("util", self.util, {"t": 105.0, "text": "hi", "session": None})]
        with um.patch.object(C, "pending", return_value=waiting), self.claude() as run:
            self.assertEqual(C.run_once(), 2)
        self.assertEqual(run.call_count, 2)
        self.assertIn("peeks drill", run.call_args_list[0][0][0][2])
        log = [json.loads(x) for x in self.log.read_text().splitlines()]
        self.assertEqual([(r["drill"], r.get("copy", False)) for r in log],
                         [("util", True), ("peeks", False), ("util", False)])

    def test_log_is_the_main_checkouts_from_a_worktree_too(self):
        # 2026-12-20: a watcher started from an ideas worktree kept its own empty log and answered his old
        # trade "test" again in the flash lineups drill
        from coach.paths import main_root
        self.assertEqual(self.real_log, main_root() / "data" / "chat.jsonl")

    def test_old_line_noted_not_answered(self):
        self.said("test", t=1.0)
        self.said("why am I sent back", t=1000.0)
        with self.claude("Lap two is blind.") as run:
            self.assertEqual(C.run_once(lambda: 1000.0 + 10), 1)
        self.assertEqual(run.call_count, 1)
        self.assertIn("why am I sent back", run.call_args[0][0][2])
        log = [json.loads(x) for x in self.log.read_text().splitlines()]
        self.assertEqual([(r["text"], r["reply"], r.get("stale", False)) for r in log],
                         [("test", None, True), ("why am I sent back", "Lap two is blind.", False)])
        out = [json.loads(x) for x in (self.util / "chat_out.jsonl").read_text().splitlines()]
        self.assertEqual(out, [{"text": "Lap two is blind.", "session": "s1", "drill": "util"}])
        with self.claude() as run:
            self.assertEqual(C.run_once(lambda: 5000.0), 0)   # both noted: never again
        run.assert_not_called()

    def test_line_with_a_bad_time_is_stale(self):
        self.assertTrue(C.stale({"t": "soon"}, 10.0))
        self.assertTrue(C.stale({"t": [1]}, 10.0))
        self.assertFalse(C.stale({"t": 9.0}, 10.0))

    def test_prompt_asks_for_the_reply_only(self):
        text = C.prompt("util", {"text": "hi", "session": "s1"})
        self.assertIn("one JSON object, nothing around it", text)
        self.assertIn("no switches yet", text)
        self.assertIn("100 HP, armor and a helmet", text)

    def test_prompt_has_what_was_just_said(self):
        self.said("drop the hint?")
        with self.claude("Hints go?"):
            C.run_once()
        self.assertIn("Hints go?", C.prompt("util", {"text": "yes", "session": "s1"}))
        self.assertNotIn("Hints go?", C.prompt("util", {"text": "yes", "session": "s2"}))

    def test_shared_folder_read_once(self):
        self.said("hi")
        with um.patch.object(serverdrills, "folder", lambda d: self.util):
            self.assertEqual(len(C.pending()), 1)

    def test_no_answer_still_noted(self):
        self.said("hello")
        with um.patch.object(C.subprocess, "run", side_effect=subprocess.TimeoutExpired("claude", 1)):
            self.assertEqual(C.answer("util", self.util, C.pending()[0][2]), C.FALLBACK)
        self.said("again", t=2.0)
        with self.claude(""):
            self.assertEqual(C.run_once(), 1)
        self.assertEqual([json.loads(x)["reply"] for x in self.log.read_text().splitlines()], [C.FALLBACK, C.FALLBACK])

    def test_long_reply_cut(self):
        with self.claude("word " * 200):
            self.assertLessEqual(len(C.parsed(C.ask("q") or "")["reply"]), C.MAX_REPLY)

    def peek(self, text: str) -> tuple[Path, dict]:
        f = self.util.parent / "peekreplay"
        f.mkdir(exist_ok=True)
        return f, {"t": 1.0, "session": "s1", "map": "de_dust2", "text": text}

    def test_a_plain_switch_needs_no_claude(self):
        f, m = self.peek("spray off")
        with self.claude() as run:
            self.assertEqual(C.answer("peeks", f, m), "Spray off.")
        run.assert_not_called()
        self.assertEqual(drillswitch.off(f), ["spray"])
        self.assertEqual(json.loads(self.log.read_text())["set"], {"spray": False})

    def test_claude_throws_a_switch_and_hands_on_a_change(self):
        f, m = self.peek("the spray rule is useless, drop it, and make the gun an AWP")
        said = {"reply": "Spray is off.", "set": {"spray": False, "hp": False}, "change": {"title": "AWP", "change": "Give him an AWP"}}
        with self.claude("```json\n" + json.dumps(said) + "\n```"), um.patch.object(chatideas, "start") as start:
            self.assertEqual(C.answer("peeks", f, m), "Spray is off.")
        start.assert_called_once_with()
        self.assertEqual(drillswitch.off(f), ["spray"])
        log = json.loads(self.log.read_text())
        self.assertEqual((log["set"], log["idea"]), ({"spray": False}, chatideas.changes()[0]["id"]))

    def test_a_problem_with_what_to_do_goes_to_claude(self):
        f, m = self.peek("the marks are broken, remove them")
        with self.claude(json.dumps({"reply": "Gone.", "set": {"spray": False}, "change": None})):
            self.assertEqual(C.answer("peeks", f, m), "Gone.")
        self.assertTrue(json.loads(self.log.read_text())["bug"])
        with self.claude(""):
            self.assertIn("Logged as a bug", C.answer("peeks", f, m))
        with self.claude() as run:
            self.assertIn("Logged as a bug", C.answer("peeks", f, {**m, "text": "I am stuck"}))
        run.assert_not_called()

    def test_an_answer_that_is_no_object_is_the_reply(self):
        for res in ("Hold still.", "{not json}", '{"set": {}}', "[1]"):
            self.assertEqual(C.parsed(res), {"reply": res})

    def test_how_is_the_full_rules_when_the_drill_has_them(self):
        self.drills.write_text(json.dumps({"drills": [{"id": "util", "how": "Short.", "rules": "Flash the bots, all of it."}]}))
        self.assertEqual(C.how("util"), "Flash the bots, all of it.")

    def test_how_without_rules(self):
        self.drills.unlink()
        self.assertEqual(C.how("util"), "")

    def test_watch_polls_until_told(self):
        left = iter([True, True, False])
        slept = []
        with um.patch.object(C, "run_once", return_value=0) as once:
            C.watch(lambda: next(left), slept.append)
        self.assertEqual((once.call_count, slept), (2, [C.POLL_S, C.POLL_S]))

    def test_unit_bound_to_the_server(self):
        with um.patch.object(C.subprocess, "run", return_value=done()) as run:
            self.assertTrue(C.start_unit())
        cmd = run.call_args_list[-1][0][0]
        self.assertIn(f"BindsTo={C.SERVER_UNIT}", cmd)
        self.assertEqual(cmd[-3:], ["-m", "coach.drillchat", "--watch"])
        self.assertEqual(C.SERVER_UNIT, peekserver.UNIT)

    def test_main(self):
        with um.patch.object(C, "watch") as w:
            self.assertEqual(C.main(["--watch"]), 0)
        w.assert_called_once()
        with um.patch.object(C, "run_once", return_value=0), um.patch("sys.argv", ["drillchat"]):
            self.assertEqual(C.main(), 0)

    def test_review_asks_about_chat(self):
        from coach import sessionreview
        self.assertIn("game chat", sessionreview.prompt({}))
        self.assertIn("never by how fast he threw", sessionreview.prompt({}))   # coach.throwrule


if __name__ == "__main__":
    unittest.main()
