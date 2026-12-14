#!/usr/bin/env bash
# Install or update the local CS2 dedicated server for the replayed peek drill.
#
# Everything goes into its own folder (default ~/.local/share/cs2-coach), never
# into the Steam client's CS2: the client stays VAC-clean. Safe to re-run; each
# step only works when something is missing or out of date:
#   1. steamcmd (Valve's tarball)
#   2. the CS2 dedicated server (app 730, anonymous login); app_update also
#      brings it up to date after a CS2 update (old servers stop working)
#   3. Metamod:Source 2.0 (latest dev build) and CounterStrikeSharp (latest
#      release, with the .NET runtime): new releases follow CS2 updates
#   4. gameinfo.gi of the SERVER loads Metamod (an update rewrites the file)
#   5. the PeekReplay plugin (plugins/PeekReplay), built with dotnet
#   6. bin/cs2-peeksrv: the server binary under another name, so `pgrep -x cs2`
#      (the coach, cs2-shield, the input recorder) only ever sees the game client
#
#   tools/peekserver/install.sh            install / update everything
#   tools/peekserver/install.sh --plugin   only rebuild and copy the plugin
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"
BASE="${CS2COACH_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/cs2-coach}"
STEAMCMD="$BASE/steamcmd"
SERVER="$BASE/cs2-server"
CSGO="$SERVER/game/csgo"
BIN="$SERVER/game/bin/linuxsteamrt64"
STAMPS="$BASE/versions"
readonly REPO BASE STEAMCMD SERVER CSGO BIN STAMPS
readonly STEAMCMD_URL="https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz"
readonly MMS_DROP="https://mms.alliedmods.net/mmsdrop/2.0"
readonly CSS_API="https://api.github.com/repos/roflmuffin/CounterStrikeSharp/releases/latest"
readonly SRV_NAME="cs2-peeksrv"

say() { printf '  %s\n' "$*"; }

stamp_is() { [[ -f "$STAMPS/$1" && "$(cat "$STAMPS/$1")" == "$2" ]]; }
stamp_set() { mkdir -p "$STAMPS" && printf '%s' "$2" >"$STAMPS/$1"; }

install_steamcmd() {
    if [[ -x "$STEAMCMD/steamcmd.sh" ]]; then
        say "steamcmd: present"
        return
    fi
    say "steamcmd: downloading"
    mkdir -p "$STEAMCMD"
    curl -fsSL "$STEAMCMD_URL" | tar -xz -C "$STEAMCMD"
}

# The first run downloads ~60 GB; later runs only check (a minute) or patch.
update_server() {
    say "CS2 dedicated server: app_update 730 into $SERVER"
    mkdir -p "$SERVER"
    local try
    for try in 1 2 3; do  # steamcmd often fails once while it updates itself
        if "$STEAMCMD/steamcmd.sh" +force_install_dir "$SERVER" +login anonymous \
            +app_update 730 +quit; then
            [[ -x "$BIN/cs2" ]] && return
        fi
        say "steamcmd failed (try $try), again"
    done
    echo "Error: the CS2 server did not install (see steamcmd output above)" >&2
    exit 1
}

install_metamod() {
    local name
    name="$(curl -fsSL "$MMS_DROP/mmsource-latest-linux")"
    if stamp_is metamod "$name" && [[ -d "$CSGO/addons/metamod" ]]; then
        say "Metamod:Source: $name (current)"
        return
    fi
    say "Metamod:Source: installing $name"
    curl -fsSL "$MMS_DROP/$name" | tar -xz -C "$CSGO"
    stamp_set metamod "$name"
}

install_css() {
    local json tag url tmp
    json="$(curl -fsSL "$CSS_API")"
    tag="$(printf '%s' "$json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["tag_name"])')"
    url="$(printf '%s' "$json" | python3 -c 'import json,sys
for a in json.load(sys.stdin)["assets"]:
    if a["name"].startswith("counterstrikesharp-with-runtime-linux-"):
        print(a["browser_download_url"]); break')"
    if stamp_is css "$tag" && [[ -d "$CSGO/addons/counterstrikesharp" ]]; then
        say "CounterStrikeSharp: $tag (current)"
        return
    fi
    say "CounterStrikeSharp: installing $tag"
    tmp="$(mktemp -d)"
    curl -fsSL -o "$tmp/css.zip" "$url"
    # Keep the plugin's own config across updates; the zip only brings CSS's files.
    python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$tmp/css.zip" "$CSGO"
    rm -rf "$tmp"
    stamp_set css "$tag"
}

# Metamod loads only if the server's gameinfo.gi lists it before the game itself.
patch_gameinfo() {
    local gi="$CSGO/gameinfo.gi"
    if grep -q 'csgo/addons/metamod' "$gi"; then
        say "gameinfo.gi: loads Metamod"
        return
    fi
    say "gameinfo.gi: adding Metamod"
    sed -i 's#^\(\s*\)Game_LowViolence\(\s*\)csgo_lv.*#&\n\1Game\2csgo/addons/metamod#' "$gi"
    grep -q 'csgo/addons/metamod' "$gi" || { echo "Error: could not patch $gi" >&2; exit 1; }
}

css_version() { sed 's/^v//' "$STAMPS/css"; }

build_plugin() {
    local src="$REPO/plugins/PeekReplay" out="$CSGO/addons/counterstrikesharp/plugins/PeekReplay"
    local ver want
    ver="$(css_version)"
    want="$ver:$(cd "$src" && find . -name '*.cs' -o -name '*.csproj' | sort | xargs cat | sha1sum | cut -c1-12)"
    if stamp_is plugin "$want" && [[ -f "$out/PeekReplay.dll" ]]; then
        say "PeekReplay plugin: built (current)"
        return
    fi
    say "PeekReplay plugin: building against CounterStrikeSharp $ver"
    DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 \
        dotnet build "$src/PeekReplay.csproj" -c Release -p:CssVersion="$ver" -o "$BASE/build/PeekReplay" -v quiet -nologo
    mkdir -p "$out"
    cp "$BASE/build/PeekReplay/PeekReplay.dll" "$out/"
    stamp_set plugin "$want"
}

# A second name for the server binary (same folder: it finds its libraries there).
link_binary() {
    ln -sfn cs2 "$BIN/$SRV_NAME"
    mkdir -p "$CSGO/peekreplay"
    say "server binary: $BIN/$SRV_NAME"
}

main() {
    if ! command -v dotnet >/dev/null 2>&1; then
        echo "Error: dotnet is missing (sudo pacman -S dotnet-sdk)" >&2
        exit 1
    fi
    if pgrep -x "$SRV_NAME" >/dev/null 2>&1; then
        say "the peek server is running (a drill is on): update it later"
        return
    fi
    if [[ "${1:-}" == "--plugin" ]]; then
        build_plugin
        return
    fi
    install_steamcmd
    update_server
    install_metamod
    install_css
    patch_gameinfo
    build_plugin
    link_binary
}

main "$@"
