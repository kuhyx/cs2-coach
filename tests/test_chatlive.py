"""The chat reply reads the live session's map (idea 1797685314-3, review 1797685314: "the map reads as None, no
routes" while the peeks session ran on de_dust2)."""
from __future__ import annotations

import json
import subprocess
import unittest
import unittest.mock as um
from pathlib import Path
from tempfile import TemporaryDirectory

from coach import chatlive
from coach import drillchat as C
from coach import serverdrills

NOBODY = {"t": 100.0, "drill": "TradeDrill", "session": None, "map": None, "text": "what do I do", "hud": ""}


class LiveSession(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "drills.json").write_text(json.dumps({"drills": []}))
        for target, name, v in ((C, "LOG", self.root / "chat.jsonl"), (C, "DRILLS", self.root / "drills.json"),
                                (serverdrills, "folder", lambda d: self.root / serverdrills.DRILLS[d].plugin.lower()),
                                (C.time, "time", lambda: 150.0)):
            patcher = um.patch.object(target, name, v)
            patcher.start()
            self.addCleanup(patcher.stop)

    def up(self, drill: str, body: object) -> Path:
        f = serverdrills.folder(drill)
        f.mkdir(exist_ok=True)
        (f / "session.json").write_text(body if isinstance(body, str) else json.dumps(body))
        return f

    def test_live_is_the_drill_with_a_session_json(self):
        self.assertIsNone(chatlive.live())
        self.up("util", "not json")
        self.up("trade", [1])
        self.up("xhair", {"id": "s0"})   # no map
        self.assertIsNone(chatlive.live())
        f = self.up("peeks", {"id": "1797-de_dust2", "map": "de_dust2"})
        self.assertEqual(chatlive.live(), {"drill": "peeks", "session": "1797-de_dust2", "map": "de_dust2", "folder": f})

    def test_the_newest_of_two_session_files_is_live(self):
        self.up("peeks", {"id": "old", "map": "de_mirage"})
        new = self.up("strafe", {"id": "new", "map": "de_inferno"})
        import os
        os.utime(serverdrills.folder("peeks") / "session.json", (1, 1))
        self.assertEqual(chatlive.live()["folder"], new)

    def test_a_row_with_its_own_session_keeps_it(self):
        m = {**NOBODY, "session": "mine", "map": "de_nuke"}
        self.up("peeks", {"id": "other", "map": "de_dust2"})
        self.assertEqual(chatlive.resolve("trade", Path("/t"), m), ("trade", Path("/t"), m))

    def test_a_row_without_takes_the_live_one(self):
        f = self.up("peeks", {"id": "s-de_dust2", "map": "de_dust2"})
        d, folder, m = chatlive.resolve("trade", Path("/t"), NOBODY)
        self.assertEqual((d, folder, m["session"], m["map"], m["drill"]), ("peeks", f, "s-de_dust2", "de_dust2", "peeks"))

    def test_nothing_live_leaves_the_row(self):
        self.assertEqual(chatlive.resolve("trade", Path("/t"), NOBODY), ("trade", Path("/t"), NOBODY))

    def test_reply_to_a_session_less_row_is_about_the_live_map_and_goes_to_its_drill(self):
        peeks = self.up("peeks", {"id": "s-de_dust2", "map": "de_dust2"})
        trade = serverdrills.folder("trade")
        trade.mkdir()
        (trade / "chat_in.jsonl").write_text(json.dumps(NOBODY) + "\n")
        done = subprocess.CompletedProcess([], 0, json.dumps({"result": "Hold the angle."}), "")
        with um.patch.object(C.subprocess, "run", return_value=done) as run:
            self.assertEqual(C.run_once(), 1)
        prompt = run.call_args[0][0][2]
        self.assertIn("peeks drill on de_dust2", prompt)
        self.assertNotIn("None", prompt)
        self.assertEqual(json.loads((peeks / "chat_out.jsonl").read_text()),
                         {"text": "Hold the angle.", "session": "s-de_dust2", "drill": "peeks"})
        self.assertFalse((trade / "chat_out.jsonl").exists())
        row = json.loads((self.root / "chat.jsonl").read_text())
        self.assertEqual((row["drill"], row["session"], row["map"], row["reply"]),
                         ("peeks", "s-de_dust2", "de_dust2", "Hold the angle."))

    def test_prompt_without_any_map_does_not_call_it_none(self):
        text = C.prompt("trade", NOBODY)
        self.assertNotIn("on None", text)
        self.assertIn("no map is up", text)


if __name__ == "__main__":
    unittest.main()
