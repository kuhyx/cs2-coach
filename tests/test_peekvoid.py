import json
import re
import tempfile
import unittest
from pathlib import Path

from coach import peekvoid, serverdrills

PLUGINS = Path(__file__).resolve().parent.parent / "plugins"
CS = (PLUGINS / "PeekReplay/PeekReplay.Chat.cs").read_text()


def rep(gt, label="A", result="lost"):
    return {"session": "s", "label": label, "result": result, "rep_gt": gt}


def void(gt, label="A", running="B"):
    return {"session": "s", "event": "void", "why": "chat", "running": running, "void_rep_gt": gt,
            "void_label": label, "void_result": "lost"}


class PeekVoid(unittest.TestCase):
    def test_fold_drops_the_named_rep_before_the_void(self):
        rows = [rep(1.0), rep(2.0, "B"), void(2.0, "B"), rep(5.0, "B"), {"event": "timeup"}]
        self.assertEqual(peekvoid.fold(rows), [rep(1.0), void(2.0, "B"), rep(5.0, "B"), {"event": "timeup"}])
        plain = rows[:2]
        self.assertIs(peekvoid.fold(plain), plain)  # no void: as is
        only = {"event": "void", "why": "chat", "running": "A", "void_rep_gt": None}  # nothing dropped
        self.assertEqual(peekvoid.fold([rep(1.0), only]), [rep(1.0), only])
        self.assertEqual(peekvoid.fold([void(9.0), rep(9.0)]), [void(9.0), rep(9.0)])  # a later rep stays

    def test_rows_are_folded(self):
        with tempfile.TemporaryDirectory() as d:
            lines = [rep(1.0), void(1.0), rep(4.0), {"session": "x", "result": "won", "rep_gt": 1.0}]
            (Path(d) / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines))
            self.assertEqual(serverdrills.rows("peeks", "s", Path(d)), [void(1.0), rep(4.0)])

    def test_checks(self):
        ok = [rep(1.0), rep(2.0, "B"), void(2.0, "B", "C"), rep(5.0, "B")]
        self.assertEqual(peekvoid.checks(peekvoid.fold(ok)), [(peekvoid.VOIDED, True), (peekvoid.AGAIN, True)])
        self.assertEqual(peekvoid.checks(ok), [(peekvoid.VOIDED, True), (peekvoid.AGAIN, False)])  # not folded
        self.assertEqual(peekvoid.checks([rep(1.0), void(1.0), rep(5.0, "C")]),
                         [(peekvoid.VOIDED, True), (peekvoid.AGAIN, False)])  # another spot next
        self.assertEqual(peekvoid.checks([void(1.0)]), [(peekvoid.VOIDED, True), (peekvoid.AGAIN, False)])  # none next
        none = [rep(1.0), void(1.0, running=None)]
        self.assertEqual(peekvoid.checks(none), [(peekvoid.VOIDED, False), (peekvoid.AGAIN, False)])

    def test_plugin_wiring(self):
        self.assertEqual(float(re.search(r"VoidS = ([\d.]+)f", CS).group(1)), 5.0)
        for k in ('"void"', '"chat"', '"running"', '"void_rep_gt"', '"void_label"', '"void_result"'):
            self.assertIn(k, CS)
        self.assertIn("Chatted = ChatVoid", (PLUGINS / "PeekReplay/PeekReplay.cs").read_text())
        self.assertIn("_d.ChatHeld(StartRep)", (PLUGINS / "PeekReplay/PeekReplay.cs").read_text())
        self.assertIn("Chatted();", (PLUGINS / "DrillCore/Chat.cs").read_text())


if __name__ == "__main__":
    unittest.main()
