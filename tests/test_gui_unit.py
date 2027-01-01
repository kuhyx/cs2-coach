"""The coach's own unit has the desktop's display (kuhy, 2027-01-01: three trade starts, no CS2 and no join)."""
from __future__ import annotations

from coach.paths import ROOT


def test_the_coach_service_names_its_display() -> None:
    """Started at boot before i3 imports DISPLAY, Steam could not open X and the join never saw CS2's window."""
    lines = (ROOT / "systemd" / "cs2-coach-gui.service").read_text().splitlines()
    assert "Environment=DISPLAY=@DISPLAY@" in lines
    assert "Environment=XAUTHORITY=@XAUTHORITY@" in lines
