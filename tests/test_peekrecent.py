import unittest
from unittest import mock

from coach import peekangle, peekback, peekbias, peekburst, peekearly, peekfirstoff, peeknadefight, peeknadeuse, peekoff, peekother, peekprep, peekrecent, peeksight, peekslow, peekslump, peekstage, peekstopcheck, peekstuck, peektest, peekutilfirst, serverdrills


def rep(label, counted, lap=1, result=None):
    return {"label": label, "lap": lap, "counted": counted, "result": result or ("won" if counted else "lost")}


W, L = True, False


class ClearedAfter(unittest.TestCase):
    def test_two_of_the_last_three(self):
        # review 1797601184: wins far apart clear nothing; its last 3 at W L W clear it, at its 6th rep
        reps = [rep("a", W), rep("a", L), rep("a", L), rep("a", W), rep("b", L), rep("a", L), rep("a", W)]
        self.assertEqual(peekrecent.cleared_after(reps, 2), ({"a": 6, "b": None}, True))
        old = [rep("a", W), rep("a", L), rep("a", L), rep("a", L), rep("a", W)]  # 2 wins in all, 1 in the last 3
        self.assertEqual(peekrecent.cleared_after(old, 2), ({"a": None}, True))

    def test_away_and_later_laps_are_no_reps(self):
        reps = [rep("a", L, result="timeout_afk"), rep("a", W), rep("a", W), rep("a", L, lap=2)]
        self.assertEqual(peekrecent.cleared_after(reps, 2), ({"a": 2}, True))

    def test_played_on_after_its_clear(self):
        self.assertEqual(peekrecent.cleared_after([rep("a", W), rep("a", W), rep("a", L)], 2), ({"a": 2}, False))
        self.assertEqual(peekrecent.cleared_after([rep("a", W), rep("a", L)], 1), ({"a": 1}, False))

    def test_more_wins_needed_than_the_window(self):
        reps = [rep("a", W)] * 3 + [rep("a", W)]
        self.assertEqual(peekrecent.cleared_after(reps, 4), ({"a": 4}, True))


class Checks(unittest.TestCase):
    ROWS = [rep("a", L), rep("a", W), rep("b", W), rep("a", L, lap=2),
            {"event": "timeup", "cleared": 2, "spots": 3, "cleared_after": {"a": 2, "b": 1, "c": None}}]

    def ok(self, rows, **kw):
        with mock.patch.object(peektest, "checks", side_effect=lambda reps, more_maps: [("own", len(reps) == 4 and more_maps)]), \
                mock.patch.object(peeknadeuse, "checks", return_value=[]), mock.patch.object(peekprep, "checks", return_value=[]), \
                mock.patch.object(peekother, "checks", return_value=[]), mock.patch.object(peeknadefight, "checks", return_value=[]), \
                mock.patch.object(peekangle, "checks", return_value=[]), \
                mock.patch.object(peekutilfirst, "checks", return_value=[]), mock.patch.object(peekstage, "checks", return_value=[]), \
                mock.patch.object(peekslow, "checks", return_value=[]), mock.patch.object(peekstopcheck, "checks", return_value=[]), mock.patch.object(peekstuck, "checks", return_value=[]), mock.patch.object(peekoff, "checks", return_value=[]), \
                mock.patch.object(peekslump, "checks", return_value=[]), \
                mock.patch.object(peeksight, "checks", return_value=[]), \
                mock.patch.object(peekbias, "checks", return_value=[]), \
                mock.patch.object(peekfirstoff, "checks", return_value=[]), \
                mock.patch.object(peekearly, "checks", return_value=[]), \
                mock.patch.object(peekback, "checks", return_value=[]):
            return dict(peekrecent.checks(rows, **kw))

    def test_nade_checks_staged_left_out_with_more_maps(self):
        with mock.patch.object(peektest, "checks", return_value=[]), \
                mock.patch.object(peeknadeuse, "checks", return_value=[("l", True), ("r", True), ("s", False)]), \
                mock.patch.object(peekprep, "checks", return_value=[]), \
                mock.patch.object(peekother, "checks", return_value=[("ol", True), ("or", True), ("os", False)]), \
                mock.patch.object(peeknadefight, "checks", return_value=[]), \
                mock.patch.object(peekangle, "checks", return_value=[]), \
                mock.patch.object(peekutilfirst, "checks", return_value=[]), mock.patch.object(peekstage, "checks", return_value=[]), \
                mock.patch.object(peekslow, "checks", return_value=[]), mock.patch.object(peekstopcheck, "checks", return_value=[]), mock.patch.object(peekstuck, "checks", return_value=[]), mock.patch.object(peekoff, "checks", return_value=[]), \
                mock.patch.object(peekslump, "checks", return_value=[]), \
                mock.patch.object(peeksight, "checks", return_value=[]), \
                mock.patch.object(peekbias, "checks", return_value=[]), \
                mock.patch.object(peekfirstoff, "checks", return_value=[]), \
                mock.patch.object(peekearly, "checks", return_value=[]), \
                mock.patch.object(peekback, "checks", return_value=[]):
            self.assertEqual([n for n, _ in peekrecent.checks([], more_maps=True)][:4], ["l", "r", "ol", "or"])
            self.assertEqual([n for n, _ in peekrecent.checks([])][:6], ["l", "r", "s", "ol", "or", "os"])

    def test_rule_and_end_row(self):
        self.assertEqual(self.ok(self.ROWS, more_maps=True), {"own": True, peekrecent.RULE: True, peekrecent.LOGGED: True})

    def test_bad_end_row(self):
        end = self.ROWS[-1]
        for bad in ({"a": 3, "b": 1}, {"b": 1}, None):
            out = self.ok([*self.ROWS[:-1], end | {"cleared_after": bad}])
            self.assertFalse(out[peekrecent.LOGGED], bad)
        self.assertFalse(self.ok(self.ROWS[:-1])[peekrecent.LOGGED])  # no end row

    def test_rule_broken(self):
        out = self.ok([rep("a", W), rep("a", L), {"event": "timeup", "cleared_after": {"a": 1}}])
        self.assertEqual((out[peekrecent.RULE], out[peekrecent.LOGGED]), (False, True))
        self.assertFalse(self.ok([])[peekrecent.RULE])

    def test_the_self_test_reads_every_row(self):
        st = serverdrills.DRILLS["peeks"].selftest
        self.assertEqual((st.checks, st.rows), (peekburst.selftest, True))


if __name__ == "__main__":
    unittest.main()
