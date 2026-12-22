#!/usr/bin/env bash
# Install or update the local CS2 dedicated server for the server drills (replayed peeks, ...).
#
# Everything goes into its own folder (default ~/.local/share/cs2-coach), never
# into the Steam client's CS2: the client stays VAC-clean. Safe to re-run; each
# step only works when something is missing or out of date:
#   1. the CS2 game files. With Steam's CS2 on the same disk: its own files, the big
#      ones as hard links, the small ones copied (coach/steamlink.py; 0.3 GB, no
#      download, nothing of the game is written), again after each CS2 update
#   2. else steamcmd (Valve's tarball) and the CS2 dedicated server (app 730,
#      anonymous login, ~70 GB); app_update also brings it up to date after a CS2
#      update (old servers stop working). CS2COACH_SERVER_SOURCE=steamcmd: always this
#   3. Metamod:Source 2.0 (latest dev build) and CounterStrikeSharp (latest
#      release, with the .NET runtime): new releases follow CS2 updates
#   4. gameinfo.gi of the SERVER loads Metamod (an update rewrites the file)
#   5. every drill plugin (plugins/<Name>/ with a <Name>.csproj; plugins/DrillCore is
#      the shared part each one compiles in), built with dotnet
#   6. bin/cs2-peeksrv: the server binary under another name, so `pgrep -x cs2`
#      (the coach, cs2-shield, the input recorder) only ever sees the game client
#
#   tools/peekserver/install.sh            install / update everything
#   tools/peekserver/install.sh --plugin   only rebuild and copy the plugins (live too: hot reload)
#   tools/peekserver/install.sh --plugin XhairReplay   only that one
#
# CS2COACH_SERVER_TREE=test (test1, test2...): a bot e2e's own server, cs2-server-test<n>/
# (coach.testserver makes it, a copy of the live one); only --plugin, so a test build never
# reaches his game. CS2COACH_TESTED_IN=test<n>: the deploy takes that tree's build.
set -euo pipefail

REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"
BASE="${CS2COACH_SERVER_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/cs2-coach}"
STEAMCMD="$BASE/steamcmd"
TREE="${CS2COACH_SERVER_TREE:-}"   # "" the live server, "test<n>" a bot e2e's copy
SERVER="$BASE/cs2-server${TREE:+-$TREE}"
CSGO="$SERVER/game/csgo"
BIN="$SERVER/game/bin/linuxsteamrt64"
STAMPS="$BASE/versions"
readonly REPO BASE TREE STEAMCMD SERVER CSGO BIN STAMPS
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

# Steam's own game files when this PC has them (exit 3: it has not); else steamcmd, whose
# first run downloads ~70 GB and later runs only check (a minute) or patch. steamcmd may
# patch a file in place, so no file of the game stays in the folder it works on (--unlink).
update_server() {
    local try rc=0
    if [[ "${CS2COACH_SERVER_SOURCE:-}" != steamcmd ]]; then
        (cd "$REPO" && python3 -m coach.steamlink "$SERVER") || rc=$?
        [[ $rc == 0 ]] && return
        [[ $rc == 3 ]] || exit 1
    fi
    (cd "$REPO" && python3 -m coach.steamlink --unlink "$SERVER")
    install_steamcmd
    say "CS2 dedicated server: app_update 730 into $SERVER"
    mkdir -p "$SERVER"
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

# One plugin: rebuilt when CounterStrikeSharp, its sources, DrillCore's or a file its .csproj links from
# another plugin (PeekReplay/FirstStop.cs in TradeDrill) changed.
build_plugin() {
    local proj="$1" src name out ver want stamp build tested id
    src="$(dirname "$proj")"
    name="$(basename "$proj" .csproj)"
    out="$CSGO/addons/counterstrikesharp/plugins/$name"
    ver="$(css_version)"
    want="$ver:$( (cd "$src" && find . \( -path ./obj -o -path ./bin \) -prune -o \( -name '*.cs' -o -name '*.csproj' \) -print | sort | xargs cat
                  cat "$REPO"/plugins/DrillCore/*.cs
                  sed -n 's|.*Include="\(\.\./[A-Za-z]*/[^"*]*\.cs\)".*|\1|p' "$(basename "$proj")" | xargs -r cat) | sha1sum | cut -c1-12)"
    stamp="plugin-${TREE:+$TREE-}$name"  # each tree has its own build of each plugin
    if stamp_is "$stamp" "$want" && [[ -f "$out/$name.dll" ]]; then
        say "$name plugin: built (current)"
        return
    fi
    tested="${CS2COACH_TESTED_IN:-test}"  # the test server (coach.testserver slot) whose e2e ran it
    build="$BASE/build-$tested/$name"
    if [[ -z "$TREE" ]] && stamp_is "plugin-$tested-$name" "$want" && [[ -f "$build/$name.dll" ]]; then
        # the deploy after an e2e (tools/peekserver/e2e.py --deploy): the very DLL that passed, no second build
        say "$name plugin: the test server's build of these sources"
    else
        say "$name plugin: building against CounterStrikeSharp $ver"
        build="$BASE/build${TREE:+-$TREE}/$name"
        id="$(cd "$REPO" && python3 -m coach.pluginbuild "$name")"  # its ready row's build (coach.pluginbuild)
        DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 \
            dotnet build "$proj" -c Release -p:CssVersion="$ver" -p:DrillBuild="$id" -o "$build" -v quiet -nologo
    fi
    mkdir -p "$out" "$CSGO/${name,,}"  # the drill's data folder (session, ready, results)
    cp "$build/$name.dll" "$out/"
    (cd "$REPO" && python3 -m coach.pluginbuild "$name") > "$out/$name.build"  # what is deployed (coach.plugindeployed)
    stamp_set "$stamp" "$want"
}

build_plugins() {
    local proj
    for proj in "$REPO"/plugins/${1:-*}/*.csproj; do
        [[ -f "$proj" ]] || { echo "Error: no plugin ${1:-}" >&2; exit 1; }
        build_plugin "$proj"
    done
}

# A second name for the server binary (same folder: it finds its libraries there).
link_binary() {
    ln -sfn cs2 "$BIN/$SRV_NAME"
    say "server binary: $BIN/$SRV_NAME"
}

main() {
    if ! command -v dotnet >/dev/null 2>&1; then
        echo "Error: dotnet is missing (sudo pacman -S dotnet-sdk)" >&2
        exit 1
    fi
    if [[ -n "$TREE" && "${1:-}" != "--plugin" ]]; then
        echo "Error: CS2COACH_SERVER_TREE=$TREE takes --plugin only (coach.testserver makes that tree)" >&2
        exit 1
    fi
    if [[ -n "$TREE" && ! -d "$CSGO/addons/counterstrikesharp" ]]; then
        echo "Error: no $SERVER yet (coach.testserver.sync makes it)" >&2
        exit 1
    fi
    if [[ "${1:-}" == "--plugin" ]]; then
        # Safe while a drill runs: CounterStrikeSharp reloads a plugin whose dll changed, and
        # the plugin keeps its session and clock and starts the reps again (DrillCore.Drill).
        build_plugins "${2:-}"
        return
    fi
    if pgrep -x "$SRV_NAME" >/dev/null 2>&1; then
        say "the peek server is running (a drill is on): update it later (--plugin works now)"
        return
    fi
    update_server
    install_metamod
    install_css
    patch_gameinfo
    build_plugins
    link_binary
}

main "$@"
