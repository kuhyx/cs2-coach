"""One reply per chat message (idea 1797684756-1, review 1797684756: "why is there 8 of you ... there should
be exactly one claude session"): one chat row gives exactly one reply, from any number of watchers."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import unittest
import unittest.mock as um
from pathlib import Path
from tempfile import TemporaryDirectory

from coach import chatlock
from coach import drillchat as C
from coach import serverdrills
from coach.paths import ROOT

LINE = {"t": 100.0, "text": "why is there 8 of you", "session": "s1", "map": "de_mirage", "hud": ""}


def other(folder: Path, code: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", f"import sys\nfrom pathlib import Path\nfrom coach import chatlock\n{code}"],
                            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                            env={**os.environ, "FOLDER": str(folder)})


class OneReply(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.log = self.root / "chat.jsonl"
        (self.root / "drills.json").write_text(json.dumps({"drills": []}))
        for p, v in (("LOG", self.log), ("DRILLS", self.root / "drills.json")):
            patcher = um.patch.object(C, p, v)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = um.patch.object(serverdrills, "folder", lambda d: self.root / serverdrills.DRILLS[d].plugin.lower())
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = um.patch.object(C.time, "time", return_value=150.0)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.folders = {d: self.root / serverdrills.DRILLS[d].plugin.lower() for d in ("peeks", "xhair", "util")}

    def say(self, drill: str, t: float, session: str | None) -> None:
        f = self.folders[drill]
        f.mkdir(exist_ok=True)
        with (f / "chat_in.jsonl").open("a") as out:
            out.write(json.dumps({**LINE, "t": t, "drill": drill, "session": session}) + "\n")

    def replies(self) -> list[dict]:
        return [r for r in C._jsonl(self.log) if r.get("reply")]

    def test_one_row_one_reply_from_two_watchers_at_once(self):
        self.say("peeks", 100.0, "s1")
        asked, go = threading.Event(), threading.Event()
        calls = []

        def slow(_text):
            calls.append(1)
            asked.set()
            go.wait(5)
            return "One of me."

        with um.patch.object(C, "ask", slow):
            first = threading.Thread(target=C.run_once)
            first.start()
            self.assertTrue(asked.wait(5))
            self.assertEqual(C.run_once(), 0)   # the second watcher, while the first is asking: skips the line
            go.set()
            first.join(5)
            self.assertEqual(C.run_once(), 0)   # and later: the log has it
        self.assertEqual(len(calls), 1)
        self.assertEqual([r["reply"] for r in self.replies()], ["One of me."])
        self.assertEqual(len((self.folders["peeks"] / "chat_out.jsonl").read_text().splitlines()), 1)

    def test_nine_copies_a_late_one_and_a_second_pass_are_one_reply(self):
        self.say("peeks", 100.004, "s1")
        self.say("xhair", 100.001, None)
        with um.patch.object(C, "ask", return_value="One.") as ask:
            self.assertEqual(C.run_once(), 1)
            self.say("util", 100.003, None)   # a plugin's copy that reached its file after the answer
            self.assertEqual(C.run_once(), 0)
            self.assertEqual(C.run_once(), 0)
        self.assertEqual(ask.call_count, 1)
        rows = C._jsonl(self.log)
        self.assertEqual([(r["drill"], bool(r.get("copy"))) for r in rows],
                         [("xhair", True), ("peeks", False), ("util", True)])
        self.assertEqual(len(self.replies()), 1)

    def test_a_copy_two_watchers_both_see_is_logged_once(self):
        waiting = [("peeks", self.folders["peeks"], {**LINE, "t": 100.0}),
                   ("xhair", self.folders["xhair"], {**LINE, "t": 100.001, "session": None})]
        with um.patch.object(C, "pending", return_value=waiting), um.patch.object(C, "ask", return_value="One."):
            self.assertEqual(C.run_once(), 1)
            self.folders["peeks"].mkdir(exist_ok=True)
            self.assertEqual(C.run_once(), 0)
        self.assertEqual(len(C._jsonl(self.log)), 2)


class Lock(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name) / "chat_locks"

    def test_second_process_is_refused_while_held_and_a_killed_one_leaves_no_lock(self):
        child = other(self.folder, "with chatlock.locked(Path(__import__('os').environ['FOLDER']), "
                                   f"{LINE!r}) as got:\n    print(got, flush=True)\n    sys.stdin.readline()")
        self.assertEqual(child.stdout.readline().strip(), "True")
        with chatlock.locked(self.folder, LINE) as got:
            self.assertFalse(got)             # another process answers this line
        with chatlock.locked(self.folder, {**LINE, "t": 101.0}) as got:
            self.assertTrue(got)              # any other line is free
        child.kill()                          # the watcher dies mid-answer
        child.wait(5)
        with chatlock.locked(self.folder, LINE) as got:
            self.assertTrue(got)              # no stale lock: the next watcher takes the line over
        child.stdout.close()
        child.stdin.close()

    def test_the_lock_is_per_session_time_and_text(self):
        names = {chatlock.name(m) for m in (LINE, {**LINE, "t": 101}, {**LINE, "text": "x"}, {**LINE, "session": None})}
        self.assertEqual(len(names), 4)
        self.assertEqual(chatlock.name(LINE), chatlock.name(dict(LINE, drill="util")))

    def test_old_locks_go_and_an_unremovable_one_is_ignored(self):
        self.folder.mkdir()
        old, new, odd = (self.folder / n for n in ("a.lock", "b.lock", "c.lock"))
        for f in (old, new):
            f.write_text("")
        odd.mkdir()
        (odd / "x").write_text("")
        for f in (old, odd):
            os.utime(f, (1.0, 1.0))
        chatlock.prune(self.folder, 1e9)
        self.assertEqual((old.exists(), new.exists(), odd.exists()), (False, True, True))

    def test_locking_prunes(self):
        self.folder.mkdir()
        old = self.folder / "a.lock"
        old.write_text("")
        os.utime(old, (1.0, 1.0))
        with chatlock.locked(self.folder, LINE, now=1e9) as got:
            self.assertTrue(got)
        self.assertFalse(old.exists())


if __name__ == "__main__":
    unittest.main()
