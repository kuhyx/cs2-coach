"""Radar images and map transforms for the app's top-down map view.

CS2 keeps them in its VPK: resource/overviews/<map>.txt (the world corner and scale of
the radar) and panorama/images/overheadmaps/<map>_radar_psd.vtex_c (the image). We read
OUR server copy's VPK (never the Steam client's files) with Source2Viewer-CLI
(ValveResourceFormat), downloaded once to ~/.cache, and keep the PNGs and one
overviews.json in ~/.local/share/cs2-coach/radar. Valve's images stay out of the repo.

A world point (x, y) sits at pixel ((x - pos_x) / scale, (pos_y - y) / scale) of the
1024 px radar. Maps with two floors (nuke, vertigo, train) also have <map>_lower.png:
a point below `lower_below` (z) is on it.

Usage: python -m coach.radar [--force]
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from coach import serverdrills

RADAR = Path.home() / ".local" / "share" / "cs2-coach" / "radar"
VRF_DIR = Path.home() / ".cache" / "cs2-coach" / "vrf"
VRF_URL = "https://github.com/ValveResourceFormat/ValveResourceFormat/releases/download/21.2/cli-linux-x64.zip"
VRF_SHA256 = "e097d2d69854fa28d2ae7bd3698de23fc922f64a89037abedb3ed8b34527f8ba"  # of the release above
INDEX = "overviews.json"
NAME = re.compile(r"^[a-z0-9_]{1,40}$")
_NUM = r'"{key}"\s+"(-?[\d.]+)"'


def vpk() -> Path:
    return serverdrills.server_home() / "cs2-server" / "game" / "csgo" / "pak01_dir.vpk"


def parse_overview(text: str) -> dict | None:
    """pos_x, pos_y, scale (and lower_below: the z under which the lower radar applies)."""
    out: dict = {}
    for key in ("pos_x", "pos_y", "scale"):
        m = re.search(_NUM.format(key=key), text)
        if not m:
            return None
        out[key] = float(m.group(1))
    m = re.search(r'"lower"[^{]*\{[^}]*"AltitudeMax"\s+"(-?[\d.]+)"', text)
    if m:
        out["lower_below"] = float(m.group(1))
    return out


def vrf() -> Path:
    """Source2Viewer-CLI, downloaded on first use."""
    exe = VRF_DIR / "Source2Viewer-CLI"
    if exe.is_file():
        return exe
    VRF_DIR.mkdir(parents=True, exist_ok=True)
    z = VRF_DIR / "cli.zip"
    urllib.request.urlretrieve(VRF_URL, z)  # noqa: S310 - fixed https URL
    if hashlib.sha256(z.read_bytes()).hexdigest() != VRF_SHA256:
        z.unlink()
        raise OSError("Source2Viewer-CLI: wrong SHA-256, nothing was installed")
    with zipfile.ZipFile(z) as f:
        f.extractall(VRF_DIR)
    z.unlink()
    exe.chmod(0o755)
    return exe


def _decompile(src: Path, out: Path) -> None:
    subprocess.run([str(vrf()), "-i", str(src), "-f", "resource/overviews/,panorama/images/overheadmaps/",
                    "-e", "txt,vtex_c", "-d", "-o", str(out), "-q"], capture_output=True, timeout=600, check=True)


def collect(out: Path, dest: Path) -> dict:
    """Copy each map with an overview and a radar image to dest; the index of them."""
    index = {}
    pngs = out / "panorama" / "images" / "overheadmaps"
    for txt in sorted((out / "resource" / "overviews").glob("*.txt")):
        name, ov = txt.stem, parse_overview(txt.read_text(errors="replace"))
        img = pngs / f"{name}_radar_psd.png"
        if ov is None or not NAME.match(name) or not img.is_file():
            continue
        shutil.copyfile(img, dest / f"{name}.png")
        lower = pngs / f"{name}_lower_radar_psd.png"
        if "lower_below" in ov and lower.is_file():
            shutil.copyfile(lower, dest / f"{name}_lower.png")
        else:
            ov.pop("lower_below", None)
        index[name] = ov
    return index


def extract(force: bool = False) -> bool:
    """Refresh the radar folder when the server's VPK is newer. False when there is no VPK."""
    src = vpk()
    if not src.is_file():
        return False
    idx = RADAR / INDEX
    if not force and idx.is_file() and idx.stat().st_mtime >= src.stat().st_mtime:
        return True
    RADAR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        _decompile(src, Path(tmp))
        index = collect(Path(tmp), RADAR)
    idx.write_text(json.dumps(index, indent=1))
    return True


def overviews() -> dict:
    try:
        d = json.loads((RADAR / INDEX).read_text())
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def image(name: str) -> Path | None:
    """The PNG for `de_dust2` or `de_nuke_lower`; None for a bad or unknown name."""
    if not NAME.match(name):
        return None
    f = RADAR / f"{name}.png"
    return f if f.is_file() else None


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        ok = extract(force="--force" in args)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"radar: {e}", file=sys.stderr)
        return 1
    print(f"radar: {len(overviews())} maps in {RADAR}" if ok else "radar: no server VPK yet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
