"""Queue CS2 (app 730) for download and set its launch options, without clicking.

Steam must be shut down while its files are edited; the script does that and restarts Steam.
Usage: python tools/steam_setup.py [--launch-options "+exec autoexec"]
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

import vdf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from coach.paths import steam_root, steamid64  # noqa: E402

APPID = "730"
MANIFEST = {
    "AppState": {
        "appid": APPID, "Universe": "1", "name": "Counter-Strike 2", "StateFlags": "1026",
        "installdir": "Counter-Strike Global Offensive", "LastUpdated": "0", "UpdateResult": "0",
        "SizeOnDisk": "0", "buildid": "0", "BytesToDownload": "0", "BytesDownloaded": "0",
        "AutoUpdateBehavior": "0", "AllowOtherDownloadsWhileRunning": "0", "ScheduledAutoUpdate": "0",
        "UserConfig": {"language": "english"}, "MountedConfig": {"language": "english"},
    }
}


def steam_running() -> bool:
    return subprocess.run(["pgrep", "-x", "steam"], capture_output=True).returncode == 0 or \
        subprocess.run(["pgrep", "-f", "steamrt64/steam"], capture_output=True).returncode == 0


def shutdown() -> None:
    if not steam_running():
        return
    subprocess.run(["steam", "-shutdown"], capture_output=True)
    for _ in range(60):
        if not steam_running():
            return
        time.sleep(1)
    raise SystemExit("Steam did not shut down in 60 s")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--launch-options", default="+exec autoexec")
    a = ap.parse_args()
    root, sid = steam_root(), steamid64()
    if not root or not sid:
        raise SystemExit("Steam not set up / not logged in yet")
    account_id = str(int(sid) - 76561197960265728)
    shutdown()

    man = root / "steamapps" / f"appmanifest_{APPID}.acf"
    if not man.exists():
        MANIFEST["AppState"]["LastOwner"] = sid
        man.write_text(vdf.dumps(MANIFEST, pretty=True))
        print(f"queued download: {man}")
    else:
        print("CS2 manifest already present, not touching it")

    lc = root / "userdata" / account_id / "config" / "localconfig.vdf"
    if lc.exists():
        shutil.copy2(lc, lc.with_suffix(".vdf.bak-cs2coach"))
        data = vdf.loads(lc.read_text(errors="replace"))
        store = data.setdefault("UserLocalConfigStore", {})
        steam = store.setdefault("Software", {}).setdefault("Valve", {}).setdefault("Steam", {})
        apps = steam.get("apps") or steam.setdefault("Apps", {})
        apps.setdefault(APPID, {})["LaunchOptions"] = a.launch_options
        lc.write_text(vdf.dumps(data, pretty=True))
        print(f"launch options for {APPID}: {a.launch_options!r}")

    subprocess.Popen(["setsid", "steam", "-silent"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, start_new_session=True)
    print("Steam restarted (-silent); download starts after login")


if __name__ == "__main__":
    main()
