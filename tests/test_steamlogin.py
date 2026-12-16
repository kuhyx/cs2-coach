"""coach.steamlogin: the CLI and GUI Steam login (password + mailed code, or a QR code).

conftest points the token at a temp dir and resets the GUI login; Steam is a fake helper()."""
from __future__ import annotations

from unittest import mock

import pytest

from coach import matchfetch as M
from coach import steamlogin as L


def test_qr_images() -> None:
    assert L.qr_svg("https://s.team/q/1/1").startswith("data:image/svg+xml;base64,")
    assert "█" in L.qr_text("https://s.team/q/1/1") or "▀" in L.qr_text("https://s.team/q/1/1")
    with mock.patch.object(L.subprocess, "run", side_effect=OSError):
        assert (L.qr_svg("u"), L.qr_text("u")) == ("", "u")
    with mock.patch.object(L.subprocess, "run", return_value=mock.Mock(stdout=b"")):
        assert L.qr_svg("u") == ""
    with mock.patch.object(L.subprocess, "run", return_value=mock.Mock(stdout="")):
        assert L.qr_text("u") == "u"


def test_end_stores_only_the_token() -> None:
    assert L._end([{"qr": "u"}, {"token": "tok", "account": "kuhy"}]) is None
    assert M.TOKEN.read_text() == "tok"
    assert L._end([{"error": "timeout"}]) == "timeout"
    assert L._end([]) == "no token"


def scripted(monkeypatch: pytest.MonkeyPatch, rows: list) -> mock.Mock:
    """A fake helper(): each row goes to on_row; a callable row runs instead (the GUI acting)."""
    p = mock.Mock()

    def fake(cmd: str, req: dict, on_row: object = None, limit: float = 0) -> list[dict]:
        p.req = req
        for r in rows:
            r() if callable(r) else on_row(r, p)  # type: ignore[operator]
        return [r for r in rows if not callable(r)]

    monkeypatch.setattr(M, "helper", fake)
    monkeypatch.setattr(L, "qr_text", lambda u: f"[{u}]")
    monkeypatch.setattr(L, "qr_svg", lambda u: f"svg:{u}")
    return p


def test_login_cli_qr(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    p = scripted(monkeypatch, [{"qr": "u1"}, {"scanned": True}, {"token": "SECRET-T"}])
    assert L.login_cli() == 0
    out = capsys.readouterr().out
    assert p.req == {"qr": True} and "[u1]" in out and "Approve" in out and "Logged in" in out and "SECRET-T" not in out
    scripted(monkeypatch, [{"error": "timeout"}])
    assert L.login_cli() == 1
    assert "login failed: timeout" in capsys.readouterr().out


def test_login_cli_password(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    rows = [{"need": "approve"}, {"need": "link"}, {"need": "code"}, {"need": "code", "email": "gmail.com", "retry": True},
            {"other": 1}, {"token": "tok"}]
    p = scripted(monkeypatch, rows)
    asked = iter([" kuhy ", " ABCDE ", "FGHIJ"])
    prompts: list[str] = []
    assert L.login_cli(True, ask=lambda q: prompts.append(q) or next(asked), secret=lambda _q: "pw") == 0
    assert p.req == {"account": "kuhy", "password": "pw"}
    assert p.stdin.write.call_args_list == [mock.call("ABCDE\n"), mock.call("FGHIJ\n")]
    assert prompts[1] == "Type the Steam Guard code: "
    assert prompts[2] == "Wrong code. Type the code Steam mailed to your gmail.com address: "
    out = capsys.readouterr().out
    assert "click its link" in out and "pw" not in M.TOKEN.read_text() and "pw" not in out


class SyncThread:
    def __init__(self, target: object, args: tuple, daemon: bool) -> None:
        self.target, self.args = target, args

    def start(self) -> None:
        self.target(*self.args)  # type: ignore[operator]


@pytest.fixture
def sync(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """Threads run at once; the GUI state as each row arrives."""
    monkeypatch.setattr(L.threading, "Thread", SyncThread)
    return []


def test_gui_qr(monkeypatch: pytest.MonkeyPatch, sync: list[dict]) -> None:
    seen = lambda: sync.append(L.state())
    scripted(monkeypatch, [{"qr": "u1"}, seen, {"other": 1}, {"scanned": True}, seen, {"token": "tok"}])
    L.start_login()
    assert sync[0]["state"] == "waiting" and sync[0]["qr"] == "svg:u1" and sync[0]["how"] == "qr"
    assert sync[1]["state"] == "scanned"
    assert L.state()["state"] == "ok" and "qr" not in L.state() and M.token_state() == "ok"
    scripted(monkeypatch, [{"error": "timeout"}])
    L.start_login("kuhy", "")  # no password: the QR code
    assert L.state() | {"since": 0} == {"state": "error", "error": "timeout", "how": "qr", "since": 0}


def test_gui_password_and_mailed_code(monkeypatch: pytest.MonkeyPatch, sync: list[dict]) -> None:
    seen = lambda: sync.append(L.state())
    p = None

    def typed(code: str, ok: bool) -> object:
        return lambda: sync.append({"ok": L.submit_code(code) == ok, **L.state()})

    p = scripted(monkeypatch, [
        typed("ABCDE", False),  # no code asked yet
        {"need": "code", "email": "gmail.com"}, seen, typed("  ", False), typed(" ab 12c ", True),
        {"need": "code", "email": "gmail.com", "retry": True}, seen,
        {"need": "approve"}, seen, {"need": "link"}, seen, {"need": "code"}, seen,
        {"token": "tok"}])
    L.start_login(" kuhy ", "pw")
    assert p.req == {"account": "kuhy", "password": "pw"}
    assert sync[0]["ok"] and sync[0]["state"] == "starting" and sync[0]["how"] == "password"
    assert sync[1]["state"] == "code" and sync[1]["email"] == "gmail.com" and not sync[1]["retry"]
    assert sync[2]["ok"] and sync[3]["ok"] and sync[3]["state"] == "checking"
    p.stdin.write.assert_called_once_with("AB12C\n")
    assert sync[4]["state"] == "code" and sync[4]["retry"]
    assert [s["state"] for s in sync[5:7]] == ["approve", "link"]
    assert sync[7]["email"] is False
    assert L.state()["state"] == "ok" and "pw" not in str(L.state()) and M.token() == "tok"


def test_submit_code_to_a_closed_helper() -> None:
    p = mock.Mock()
    p.stdin.write.side_effect = ValueError("closed")
    L._RUN["p"] = p
    L._LOGIN["state"] = "code"
    assert not L.submit_code("ABCDE")
    assert L.state()["state"] == "code"


def test_a_new_login_replaces_the_running_one(monkeypatch: pytest.MonkeyPatch, sync: list[dict]) -> None:
    old = mock.Mock()
    L._RUN.update(n=4, p=old)
    scripted(monkeypatch, [{"qr": "u1"}])
    L.start_login()
    old.kill.assert_called_once_with()
    assert L._RUN["n"] == 5 and L.state()["state"] == "error"
    # a run whose login was replaced: its rows kill it, its end changes nothing
    p = scripted(monkeypatch, [{"need": "code"}, {"token": "tok"}])
    L._gui_login({"qr": True}, 4)
    assert p.kill.call_count == 2
    assert L.state()["state"] == "error" and "p" not in L._RUN


def test_cancel() -> None:
    p = mock.Mock()
    L._RUN.update(n=1, p=p)
    L._LOGIN.update(state="code", email="gmail.com")
    L.cancel()
    p.kill.assert_called_once_with()
    assert L.state() == {"state": "idle"} and L._RUN == {"n": 2}
    L.cancel()  # nothing running
    assert L._RUN == {"n": 3}
