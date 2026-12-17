# The desktop app's installed builds, sourced by run.sh and scripts/open_ui.sh.
#
# A rebuild never touches a running window (kuhy, 2026-12-17: "make it so that the app is
# resilient to being rebuilt even in the middle of a drill or whatever"). Flutter loads fonts,
# images and other assets from its bundle while it runs, so the old rebuild (delete the bundle,
# move the new one in) pulled the files from under the window. Now each build goes into a
# folder of its own under app.d/, app-current links the newest (the next start opens it), and
# an old build goes only once no process runs from it.
# shellcheck shell=bash

readonly APP_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/cs2-coach"
readonly APP_BUILDS="$APP_ROOT/app.d"
readonly APP_LINK="$APP_ROOT/app-current"
# shellcheck disable=SC2034  # used by the sourcing scripts
readonly APP_BIN="$APP_LINK/cs2_coach"

# app_install BUNDLE: BUNDLE (flutter's build/linux/x64/release/bundle) as the current build.
app_install() {
    local dest
    dest="$APP_BUILDS/$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$APP_BUILDS"
    rm -rf "$dest.tmp"
    cp -R "$1" "$dest.tmp"
    mv -T "$dest.tmp" "$dest"
    ln -sfn "$dest" "$APP_LINK.new"
    mv -T "$APP_LINK.new" "$APP_LINK"  # a rename: the link is never missing
    app_prune
}

# app_in_use DIR: a process runs from DIR (its executable lies under it).
app_in_use() {
    local exe target
    for exe in /proc/[0-9]*/exe; do
        target="$(readlink "$exe" 2>/dev/null)" || continue
        [[ "$target" == "$1"/* ]] && return 0
    done
    return 1
}

# app_prune: every build but the current one that no window runs from (and the bundle of the
# layout before app.d/, ~/.local/share/cs2-coach/app).
app_prune() {
    local d current
    current="$(readlink -f "$APP_LINK" 2>/dev/null || true)"
    for d in "$APP_BUILDS"/* "$APP_ROOT/app"; do
        [[ -d "$d" && ! -L "$d" && "$d" != "$current" ]] || continue
        app_in_use "$d" && continue
        rm -rf "$d"
    done
}

# app_adopt: the layout before app.d/ (one bundle in app/) becomes the current build as it is.
app_adopt() {
    [[ -e "$APP_LINK" || ! -x "$APP_ROOT/app/cs2_coach" ]] || ln -sfn "$APP_ROOT/app" "$APP_LINK"
}
