"""The desktop for a live test: gatelock's agent release (gatelock 0.18.0).

A lock's input grab eats every click of the client e2e. kuhy's locks never block
agent work (kuhy, 2026-12-15), so the test asks gatelock to make the lock that holds
the grab step back for its own run: `python3 -m gatelock.agent_release`, started as
a child of the test. gatelock checks that it runs under Claude Code and started
after the lock, so kuhy cannot use it. The lock comes back when the test ends
(end(), or the test process exits), after 20 min at the latest. No ledger is
touched: the minutes he owes stay owed. gatelock logs every release (the GUI shows
the log).

gatelock's first line says what happened: released, free (no lock is up), pending
(a lock is up without a grab), refused, stuck. "failed" here: no answer at all.
"""
from __future__ import annotations

import subprocess
import time

CMD = ["/usr/bin/python3", "-m", "gatelock.agent_release"]  # the system python has gatelock; .venv has not
WORDS = {"released", "free", "pending", "refused", "stuck"}
PENDING_TRIES, PENDING_WAIT_S = 10, 3.0  # a lock just given back re-arms its grab within seconds


class Release:
    """One release, held from take() until end()."""

    def __init__(self) -> None:
        self.proc: subprocess.Popen | None = None

    def take(self, reason: str, minutes: float) -> tuple[str, str]:
        """Ask for the release. (word, gatelock's first line); word is one of WORDS or "failed".
        "pending" is asked again: right after the last run's release ends, the lock is up
        but its grab is not back yet (a live run met that, 2026-12-15)."""
        for _ in range(PENDING_TRIES - 1):
            word, line = self._ask(reason, minutes)
            if word != "pending":
                return word, line
            time.sleep(PENDING_WAIT_S)
        return self._ask(reason, minutes)

    def _ask(self, reason: str, minutes: float) -> tuple[str, str]:
        try:
            # cwd /: a gatelock source tree in the cwd would shadow the installed one
            self.proc = subprocess.Popen([*CMD, "--reason", reason, "--minutes", f"{minutes:g}"],
                                         stdout=subprocess.PIPE, text=True, cwd="/")
        except OSError as e:
            return "failed", str(e)
        line = (self.proc.stdout.readline() if self.proc.stdout else "").strip()
        word = line.split(":", 1)[0]
        if word != "released":
            self.end()
        if word not in WORDS:
            return "failed", line or "gatelock gave no answer"
        return word, line

    def end(self) -> None:
        """Give the lock back (nothing when no release is held)."""
        if self.proc is None:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if self.proc.stdout:
            self.proc.stdout.close()
        self.proc = None


def refusal(word: str, line: str, coming: str | None) -> str | None:
    """Why the client run must not go on after the release answered, or None.
    `coming`: e2e.lock_refusal's word, which counts only when no lock was up (free):
    a lock that arms during a release queues behind it, but with none held it grabs."""
    if word == "released":
        return None
    if word == "free":
        return coming
    return f"the desktop is not free ({line}): not now"
