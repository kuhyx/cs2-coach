"""The one-sentence HUD: the source check (tools/onesentence.py), DrillCore's run-time cut and XhairReplay's port."""
from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from coach import xhairbig, xhairchecks
from tools import onesentence

ROOT = Path(__file__).resolve().parent.parent
PLUGINS = ROOT / "plugins"

GOOD = '_d = new Drill<Session>(this) { OnSession = _ => { }, BigHud = true, OneSentence = true };\n'


def found(line: str) -> list[str]:
    return onesentence.problems("P.cs", GOOD + line)


class CheckTest(unittest.TestCase):
    def test_the_plugins_pass(self) -> None:
        self.assertEqual(onesentence.check(ROOT), [])
        self.assertEqual(onesentence.main(), 0)

    def test_a_drill_without_the_flags(self) -> None:
        for src in ("_d = new Drill<Session>(this) { BigHud = false };", "_d = new Drill<Session>(this);",
                    "_d = new Drill<Session>(this) { // BigHud = true, OneSentence = true\n",):
            self.assertEqual([e.split(": ")[1] for e in onesentence.problems("P.cs", src)],
                             [f"new Drill<> without {f} = true" for f in ("BigHud", "OneSentence")])

    def test_two_sentences(self) -> None:
        for line in ('_d.Flash("Not counted. Stop first", 2f);',
                     'string HudBody() => $"WON {s:0.0} s. Jiggle, then {(a ? "shoot" : "burst")}";',
                     'const string X = "Go now! \\"Stop\\" first";',
                     'var a = $"{(b ? "Done. Again" : "")}";',
                     'var v = @"He said ""stop."" Then he left";'):
            self.assertEqual(len(found(line)), 1, line)
        self.assertIn("P.cs:2: two sentences", found('_d.Flash("A b. C", 1f);')[0])

    def test_one_sentence(self) -> None:
        for line in ('_d.Flash("TRADED 0.4 s", 2f);', '_d.Flash("Long A vs. Cat in e.g. 3 s", 2f);',
                     '_d.Flash("WON\\nnot counted. Stop first", 2f);', 'const string Sig = "55 ? ? 48 ? 89";',
                     '_d.Console($"void. {n} left ({M(n)}). Again");', '_d.Trace("a. b" + "c. d");',
                     'throw new IOException("no. never");', '// "One. Two"', '/* "One. Two" */',
                     'var c = \'"\'; var t = $"{{a}} {x:0.0}";'):
            self.assertEqual(found(line), [], line)

    def test_main_names_each_problem(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "plugins" / "A" / "obj").mkdir(parents=True)
            (Path(d) / "plugins" / "A" / "A.cs").write_text('var a = "One. Two";')
            (Path(d) / "plugins" / "A" / "obj" / "B.cs").write_text('var a = "One. Two";')
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(onesentence.main(Path(d)), 1)
        self.assertEqual(err.getvalue(), "plugins/A/A.cs:1: two sentences in one HUD line: 'One. Two'\n")

    def test_an_unclosed_initializer_is_its_rest(self) -> None:
        self.assertEqual(onesentence.initializer("{ a { b }", 0), "{ a { b }")

    def test_hooks_and_ci_run_it(self) -> None:
        for f in ("tools/coverage.sh", ".github/workflows/one-sentence.yml"):
            self.assertIn("python3 tools/onesentence.py", (ROOT / f).read_text())


class ClampTest(unittest.TestCase):
    def test_drillcore_cuts_flash_and_hud_body_at_the_sentence_end(self) -> None:
        sentence = (PLUGINS / "DrillCore" / "Sentence.cs").read_text()
        self.assertIn("End.Split(l)", sentence)
        self.assertIn("Parts(text).FirstOrDefault()", sentence)
        self.assertIn("foreach (var l in rest) Console(l);", sentence)
        self.assertIn("Own(HudBody())", (PLUGINS / "DrillCore" / "Hud.cs").read_text())

    def test_the_chat_line_replaces_the_body(self) -> None:
        chat = (PLUGINS / "DrillCore" / "ChatHud.cs").read_text()
        self.assertIn("if (OneSentence) text = Sentence.First(text);", chat)
        self.assertIn('if (OneSentence && chat != "") return chat == Thinking', chat)


class XhairTest(unittest.TestCase):
    def test_the_drill_runs_one_big_sentence(self) -> None:
        main = (PLUGINS / "XhairReplay" / "XhairReplay.cs").read_text()
        self.assertIn("BigHud = true, OneSentence = true", main)
        self.assertIn("ScreenText.Clear();", main)
        self.assertNotIn("string HudBody()", main)
        big = (PLUGINS / "XhairReplay" / "XhairReplay.Big.cs").read_text()
        self.assertIn('row["hud_lines"] = _d.ShownLines;', big)
        self.assertIn('row["hud_said"] = _played = Verdict(result, clean);', big)

    def test_checks(self) -> None:
        good = {"result": "won", "hud_lines": 1, "hud_said": "CLEAN 2°"}
        self.assertEqual(xhairbig.checks([good, {"event": "timeup"}]), [(xhairbig.CHECK, True)])
        for bad in ({"hud_lines": 2}, {"hud_said": ""}, {"hud_said": "a\nb"}, {"hud_said": None}):
            self.assertEqual(xhairbig.checks([good, {**good, **bad}]), [(xhairbig.CHECK, False)])
        self.assertEqual(xhairbig.checks([]), [(xhairbig.CHECK, False)])
        self.assertIn((xhairbig.CHECK, True), xhairchecks.test_checks([good]))


if __name__ == "__main__":
    unittest.main()
