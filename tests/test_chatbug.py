"""coach.chatbug and DrillCore Bug.cs: a problem he names in chat is logged with his pawn and answered with his own
words, never explained away (idea 1797770120-1, review 1797770120: "I just cannot jump" got "Not stuck, it paused
because you stopped moving" while he was typing)."""
from __future__ import annotations

import json
import re
import subprocess
import unittest
import unittest.mock as um
from pathlib import Path
from tempfile import TemporaryDirectory

from coach import chatbug as B
from coach import drillchat as C
from coach import serverdrills
from coach.paths import ROOT

CORE = ROOT / "plugins" / "DrillCore"
# his lines of review 1797770120 (data/chat.jsonl, nades, 1797770112-de_inferno)
HIS = {"3/4 T A inferno I cant jump even though it jus jump throw I have to move around first beforfe I can jump": True,
       "no you misundertstand me I am able to move my mouse and I am not paused or anything": False,
       "I just cannot jump": True, "its like i ma stuck in this place": True, "also when i crouch i am stuck": True,
       "wtf do you mean you believe me of roruse I am telling the truth, fix it": True,
       "no you robot, it pasued becaues you stopped moving yes because i was writing the issue to you": False}
NOT = ["who am I supposed to flash", "test", "how do I fix my aim", "why am I sent back", "I can jump now", "debugged",
       "the bomb site is busy"]
YES = ["can't throw", "I can’t see the cross", "broken spawn", "the bots don't work", "it is not working", "bug!",
       "can not move", "Fix this please", "the marks are buggy"]
REP = {"session": "s1", "spot": 3, "label": "T A Site Flash  From Mid (jumpthrow)", "result": "missed"}
PAWN = {"move_type": "WALK", "actual_move_type": "WALK", "on_ground": True, "ground_entity": True, "frozen": False,
        "vz": 0.0, "duck_amount": 0.0, "pos": [1.0, 2.0, 3.0]}


def done(stdout: str = "", code: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], code, stdout, "")


class Words(unittest.TestCase):
    def test_his_lines_from_the_review(self):
        self.assertEqual({t: B.is_bug(t) for t in HIS}, HIS)

    def test_what_names_a_problem(self):
        self.assertEqual([t for t in YES if not B.is_bug(t)], [])
        self.assertEqual([t for t in NOT if B.is_bug(t)], [])
        self.assertFalse(B.is_bug(None))

    def test_the_plugin_matches_the_same_words(self):
        src = (CORE / "Bug.cs").read_text()
        cs = re.search(r'Names = @"(.*)";', src)
        assert cs is not None
        self.assertEqual(cs.group(1).replace('""', '"'), B.BUG)


class Reply(unittest.TestCase):
    def test_his_words_and_his_spot_never_a_question_or_a_pause(self):
        text = B.reply("I just cannot jump!", B.last_rep([REP]))
        self.assertTrue(text.startswith('Logged as a bug: "I just cannot jump" (last rep: T A Site Flash From Mid'), text)
        self.assertNotIn("?", text)
        for no in ("pause", "believe", "you stopped", "not stuck"):
            self.assertNotIn(no, text.lower())
        self.assertLessEqual(len(text), C.MAX_REPLY)
        self.assertEqual(B.reply("stuck", None), 'Logged as a bug: "stuck". Your player state from that moment is '
                                                 "saved with it for the fix and your session review.")

    def test_long_words_cut(self):
        text = B.reply("stuck " + "x" * 500, None)
        self.assertIn("…", text)
        self.assertLessEqual(len(text), C.MAX_REPLY)

    def test_last_rep_and_its_try(self):
        self.assertIsNone(B.last_rep([{"event": "chat", "text": "hi"}, {"event": "bug", "label": "x"}]))
        rows = [REP, {**REP, "spot": 4, "label": "Mid"}, REP, {"event": "chat", "label": "no"}]
        self.assertEqual(B.last_rep(rows), {"spot": 3, "label": "T A Site Flash From Mid (jumpthrow)", "try": 2})
        self.assertEqual(B.last_rep([{**REP, "try": 5}])["try"], 5)   # the drill's own try (util) wins
        self.assertEqual(B.last_rep([{"label": "Route"}]), {"spot": None, "label": "Route", "try": None})

    def test_take(self):
        self.assertIsNone(B.take([REP], {"text": "who do I flash"}))
        reply, note = B.take([REP], {"text": "I just cannot jump", "pawn": PAWN})
        self.assertIn("I just cannot jump", reply)
        self.assertEqual(note, {"bug": True, "last_rep": B.last_rep([REP])})


class Answer(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.log = root / "chat.jsonl"
        self.nades = root / "nadedrill"
        self.nades.mkdir()
        for p in (um.patch.object(C, "LOG", self.log), um.patch.object(C, "DRILLS", root / "drills.json"),
                  um.patch.object(serverdrills, "folder", lambda d: root / serverdrills.DRILLS[d].plugin.lower()),
                  um.patch.object(C.time, "time", return_value=200.0)):
            p.start()
            self.addCleanup(p.stop)

    def test_a_bug_line_is_logged_with_his_pawn_and_claude_is_not_asked(self):
        at = {"spot": 3, "try": 1}
        m = {"t": 100.0, "drill": "NadeDrill", "session": "s1", "map": "de_inferno", "text": "I just cannot jump",
             "hud": "PAUSED (no input): move to resume", "pawn": PAWN, "at": at}
        (self.nades / "chat_in.jsonl").write_text(json.dumps(m) + "\n")
        (self.nades / "results.jsonl").write_text(json.dumps(REP) + "\n" + json.dumps(
            {"session": "s1", "event": "bug", "text": m["text"], "pawn": PAWN, "at": at}) + "\n")
        with um.patch.object(C.subprocess, "run", return_value=done(json.dumps({"result": "Not stuck."}))) as run:
            self.assertEqual(C.run_once(), 1)
        run.assert_not_called()
        out = [json.loads(x) for x in (self.nades / "chat_out.jsonl").read_text().splitlines()]
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["text"].startswith('Logged as a bug: "I just cannot jump" (last rep: T A Site'))
        log = json.loads(self.log.read_text())
        self.assertEqual((log["bug"], log["pawn"], log["at"], log["last_rep"]["try"], log["reply"]),
                         (True, PAWN, at, 1, out[0]["text"]))

    def test_any_other_line_still_goes_to_claude_told_not_to_explain_a_pause(self):
        m = {"t": 100.0, "drill": "NadeDrill", "session": "s1", "map": "de_inferno", "text": "where do I aim"}
        (self.nades / "chat_in.jsonl").write_text(json.dumps(m) + "\n")
        with um.patch.object(C.subprocess, "run", return_value=done(json.dumps({"result": "On the cross."}))) as run:
            self.assertEqual(C.run_once(), 1)
        self.assertIn(B.RULE, run.call_args[0][0][2])
        self.assertNotIn("bug", json.loads(self.log.read_text()))

    def test_the_review_reads_bug_rows(self):
        from coach import sessionreview
        self.assertIn("event 'bug'", sessionreview.prompt({}))


class Plugin(unittest.TestCase):
    def test_take_adds_the_pawn_before_the_line_is_written(self):
        src = (CORE / "Chat.cs").read_text()
        take = src[src.index("void Take("):src.index("void PollChat(")]
        bug = take.index("Bugged(p, text, hud, line);")
        self.assertLess(take.index("var line = new"), bug)
        self.assertLess(bug, take.index("chat_in.jsonl"))

    def test_bug_row_and_pawn_snapshot(self):
        src = (CORE / "Bug.cs").read_text()
        body = src[src.index("void Bugged("):src.index("PawnNow(CCSPlayerController p)")]
        self.assertLess(body.index("if (!IsBug(text)) return;"), body.index("Row("))
        self.assertIn('["event"] = "bug"', body)
        for f in ("move_type", "actual_move_type", "on_ground", "ground_entity", "frozen", "vz", "duck_amount", "pos"):
            self.assertIn(f'["{f}"]', src)
        for k in ("FL_ONGROUND", "pawn.ActualMoveType", "pawn.GroundEntity.IsValid", "AbsVelocity.Z", "DuckAmount",
                  'N("Current")', 'N("Try")'):
            self.assertIn(k, src)


if __name__ == "__main__":
    unittest.main()
