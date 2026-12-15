# Copyright (c) 2026 Krzysztof Rudnicki. MIT License.
"""The command line: ``status`` reads the (faked) verdict, ``lock`` hands off to the gate."""
from __future__ import annotations

import runpy

import pytest

from cs2_guard import _cli
from cs2_guard.tests.conftest import NOON, World


def test_status_prints_the_verdict_for_now(capsys, world: World) -> None:
    world.credit(NOON.date(), 15)
    assert _cli.main(["status"]) == 0
    assert capsys.readouterr().out == "locked: minutes owed (2026-12-16: 15/40 verified CS2 min)\n"


def test_status_at_judges_another_moment(capsys) -> None:
    assert _cli.main(["status", "--at", "2026-12-19T08:00"]) == 0
    assert capsys.readouterr().out == "open: before 09:00 (2026-12-19: 0/130 verified CS2 min)\n"


def test_status_never_locks(monkeypatch, capsys) -> None:
    monkeypatch.setattr(_cli, "run_gate", lambda **_k: pytest.fail("status must not lock"))
    assert _cli.main(["status"]) == 0
    assert capsys.readouterr().out.startswith("locked: ")


@pytest.mark.parametrize(("argv", "production"), [(["lock"], False), (["lock", "--production"], True)])
def test_lock_runs_the_gate(monkeypatch, argv: list[str], production: bool) -> None:
    calls: list[bool] = []

    def gate(*, production: bool) -> int:
        calls.append(production)
        return 5

    monkeypatch.setattr(_cli, "run_gate", gate)
    assert _cli.main(argv) == 5
    assert calls == [production]


def test_a_command_is_required(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        _cli.main([])
    assert exc.value.code == 2
    assert "required" in capsys.readouterr().err


def test_python_m_exits_with_mains_status(monkeypatch) -> None:
    monkeypatch.setattr(_cli, "main", lambda: 7)
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("cs2_guard", run_name="__main__")
    assert exc.value.code == 7
