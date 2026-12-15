"""Every test: the drill server's marker lives in a temp dir, so no test can stop kuhy's live
server. test_practice's abort ran the real peekserver.stop(): the marker existed while a drill
ran, so each commit and push (the hooks run the suite) killed it ("app id invalid" on join)."""
from __future__ import annotations

from pathlib import Path

import pytest

from coach import peekserver


@pytest.fixture(autouse=True)
def _no_live_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(peekserver, "MARK", tmp_path / "peekserver.json")
