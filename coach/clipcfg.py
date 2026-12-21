"""The demo cfgs of the POV clip CS2 (coach.roundclips): what it plays, which keys it binds."""
from __future__ import annotations

from pathlib import Path

CFGS = ("cs2coachclip", "cs2coachbind", "cs2coachgo", "cs2coachspec", "cs2coachplay")
BINDS = {"F6": "exec cs2coachplay", "F9": "exec cs2coachgo", "F10": "exec cs2coachspec", "F11": "demoui"}


def write_cfgs(cfg: Path, m: dict) -> None:
    keys = "".join(f"bind {k} \"{v}\"\n" for k, v in BINDS.items())
    (cfg / "cs2coachclip.cfg").write_text(f"playdemo {m['dem']}\nexec cs2coachbind\n")
    (cfg / "cs2coachbind.cfg").write_text(keys)
    (cfg / "cs2coachspec.cfg").write_text(f"spec_mode 2\nspec_player \"{m['name']}\"\ndemo_resume\n")
