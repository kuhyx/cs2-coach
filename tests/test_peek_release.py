"""tools/peekserver/release.py, gatelock's agent release for the client e2e. gatelock
itself is played by small python scripts (no lock is ever touched)."""
from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]


def load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / "peekserver" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = load("peekserver_release_test", "release.py")
EC = load("peekserver_e2e_client_release_test", "e2e_client.py")


def gatelock(say: str, then: str = "", code: int = 0) -> list[str]:
    """A stand-in for `python3 -m gatelock.agent_release`: prints `say`, runs `then`, exits `code`."""
    return [sys.executable, "-c", f"import sys, time\nprint({say!r}, flush=True)\n{then}\nsys.exit({code})"]


class TakeTest(unittest.TestCase):
    def take(self, cmd: list[str]) -> tuple[R.Release, tuple[str, str]]:
        rel = R.Release()
        with mock.patch.object(R, "CMD", cmd), mock.patch.object(R, "PENDING_TRIES", 1):
            got = rel.take("cs2-coach e2e_client --drill dm", 13)
        return rel, got

    def test_released_is_held_until_end(self) -> None:
        rel, got = self.take(gatelock("released: leetcode_guard (rank 125) for at most 13 min", "time.sleep(60)"))
        self.assertEqual(got, ("released", "released: leetcode_guard (rank 125) for at most 13 min"))
        proc = rel.proc
        self.assertIsNone(proc.poll())
        rel.end()
        self.assertIsNotNone(proc.poll())
        self.assertIsNone(rel.proc)
        rel.end()  # twice: nothing

    def test_the_reason_and_cap_are_passed(self) -> None:
        with mock.patch.object(R.subprocess, "Popen", side_effect=OSError("no python")) as popen:
            self.assertEqual(R.Release().take("cs2-coach e2e_client --drill dm", 13), ("failed", "no python"))
        self.assertEqual(popen.call_args.args[0][-4:], ["--reason", "cs2-coach e2e_client --drill dm", "--minutes", "13"])
        self.assertEqual(popen.call_args.kwargs["cwd"], "/")

    def test_every_other_answer_holds_nothing(self) -> None:
        for say, code in [("free: no lock is up", 3), ("pending: study up but no grab held", 4),
                          ("refused: not under Claude Code", 2), ("stuck: leetcode_guard still holds the grab", 5)]:
            rel, got = self.take(gatelock(say, code=code))
            self.assertEqual(got, (say.split(":")[0], say))
            self.assertIsNone(rel.proc)

    def test_pending_is_asked_again_until_the_grab_is_back(self) -> None:
        answers = iter([("pending", "pending: x"), ("released", "released: x")])
        with mock.patch.object(R.Release, "_ask", side_effect=lambda *a: next(answers)) as ask, \
                mock.patch.object(R.time, "sleep") as sleep:
            self.assertEqual(R.Release().take("cs2-coach e2e_client", 5), ("released", "released: x"))
        self.assertEqual((ask.call_count, sleep.call_count), (2, 1))
        with mock.patch.object(R.Release, "_ask", return_value=("pending", "pending: x")) as ask, \
                mock.patch.object(R.time, "sleep"):
            self.assertEqual(R.Release().take("cs2-coach e2e_client", 5)[0], "pending")
        self.assertEqual(ask.call_count, R.PENDING_TRIES)

    def test_no_answer_or_a_strange_one_is_a_failure(self) -> None:
        self.assertEqual(self.take(gatelock("Traceback: no module gatelock", code=1))[1],
                         ("failed", "Traceback: no module gatelock"))
        self.assertEqual(self.take([sys.executable, "-c", "pass"])[1], ("failed", "gatelock gave no answer"))

    def test_no_stdout_pipe(self) -> None:
        proc = mock.Mock(stdout=None)
        proc.poll.return_value = 1
        with mock.patch.object(R.subprocess, "Popen", return_value=proc):
            self.assertEqual(R.Release().take("cs2-coach e2e_client", 5), ("failed", "gatelock gave no answer"))

    def test_a_release_deaf_to_sigterm_is_killed(self) -> None:
        rel = R.Release()
        rel.proc = proc = mock.Mock(stdout=None)
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired("gatelock", 10), 0]
        rel.end()
        proc.terminate.assert_called_once_with()
        proc.kill.assert_called_once_with()


class RefusalTest(unittest.TestCase):
    def test_released_goes_on_even_with_a_lock_coming(self) -> None:
        self.assertIsNone(R.refusal("released", "released: x", "a lock may come"))

    def test_free_goes_on_unless_a_lock_comes_inside_the_run(self) -> None:
        self.assertIsNone(R.refusal("free", "free: no lock is up", None))
        self.assertEqual(R.refusal("free", "free: no lock is up", "the CS2 lock may come at 18:00"),
                         "the CS2 lock may come at 18:00")

    def test_anything_else_stops(self) -> None:
        for word in ["pending", "refused", "stuck", "failed"]:
            self.assertIn("desktop is not free", R.refusal(word, f"{word}: why", None))


class DesktopEnvTest(unittest.TestCase):
    def test_an_agent_shell_gets_kuhys_display(self) -> None:
        env: dict = {}
        with mock.patch.object(EC.Path, "home", return_value=Path("/nonexistent")):
            EC.desktop_env(env)
        self.assertEqual(env, {"DISPLAY": ":0"})
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / ".Xauthority").write_text("")
            env = {"DISPLAY": ":1"}
            with mock.patch.object(EC.Path, "home", return_value=Path(home)):
                EC.desktop_env(env)
        self.assertEqual(env, {"DISPLAY": ":1", "XAUTHORITY": f"{home}/.Xauthority"})

    def test_the_process_env_by_default(self) -> None:
        with mock.patch.dict(EC.os.environ, {"DISPLAY": ":5"}):
            EC.desktop_env()
            self.assertEqual(EC.os.environ["DISPLAY"], ":5")


class TakeDesktopTest(unittest.TestCase):
    def desktop(self, word: str, coming: str | None) -> tuple[str | None, mock.Mock, str]:
        out = io.StringIO()
        with mock.patch.object(EC.RELEASE.Release, "take", return_value=(word, f"{word}: x")), \
                mock.patch.object(EC.E2E, "lock_refusal", return_value=coming) as lock, redirect_stdout(out):
            rel, why = EC.take_desktop("dm", 13, 480)
        self.assertIsInstance(rel, EC.RELEASE.Release)
        return why, lock, out.getvalue()

    def test_released_does_not_ask_the_guard(self) -> None:
        why, lock, out = self.desktop("released", "a lock may come")
        self.assertIsNone(why)
        lock.assert_not_called()
        self.assertEqual(out, "lock release: released: x\n")

    def test_free_asks_whether_a_lock_comes_inside_the_run(self) -> None:
        why, lock, _ = self.desktop("free", "the CS2 lock may come at 18:00")
        self.assertEqual(why, "the CS2 lock may come at 18:00")
        lock.assert_called_once_with(480)


if __name__ == "__main__":
    unittest.main()
