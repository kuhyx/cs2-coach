# shellcheck shell=bash
# run.sh's phone step (sourced by it, after stamps.sh): the phone gets the app/ it changed to
# (kuhy, 2026-12-17: the phone kept the old app after a change; "then create one?").
# Only when a file under app/ changed since the last build. It goes on kuhy's app store and the
# phone installs it from there (kuhy, 2026-12-22), so none has to be attached.
# A failed deploy never stops run.sh: no stamp, so the next run tries again.
# It builds in a unit of its own: an install held for the phone's minutes also held the next push's
# (kuhy, 2026-12-30: "the install should NOT take longer than 10 seconds").
readonly PHONE_UNIT=cs2-coach-phone

# start_phone_build: the unit, which runs install_phone_app with CS2C_PHONE_BUILD. While one builds,
# a second waits behind it on its lock (it finds what changed since), never a third.
start_phone_build() {
    local unit
    mkdir -p "$STAMPS"
    for unit in "$PHONE_UNIT" "$PHONE_UNIT-next"; do
        systemctl --user is-active --quiet "$unit.service" && continue
        # shellcheck disable=SC2016  # expanded by the unit's bash
        systemd-run --user --unit="$unit" --collect --quiet --property=Nice=10 --setenv=CS2C_PHONE_BUILD=1 \
            flock -o "$(dirname "$STAMPS")/phone.lock" bash -c 'source "$1" && install_phone_app' _ "$REPO/run.sh" || true
        break
    done
    echo "building in the background: journalctl --user -u '$PHONE_UNIT*' -f"
}

install_phone_app() {
    step "Phone app (release APK on the app store)"
    local app="$REPO/app" and="$REPO/app/android" rc=0
    # the sources only: a build rewrites android/.gradle and local.properties
    if fresh phone "$app/lib" "$and/app/src" "$and/app/build.gradle.kts" "$and/build.gradle.kts" \
        "$and/settings.gradle.kts" "$and/gradle.properties" "$and/gradle" "$app/pubspec.yaml" \
        "$app/pubspec.lock"; then
        echo "up to date"
        return
    fi
    later && return
    if [[ -z "${CS2C_PHONE_BUILD:-}" ]]; then
        start_phone_build
        return
    fi
    begin phone
    "$REPO/scripts/phone_app.sh" || rc=$?
    if ((rc == 0)); then
        done_ phone
    else
        echo "phone deploy failed ($rc; 48 = the app store is broken: fix it); next run.sh tries again" >&2
        notify-send -a "CS2 Coach" "CS2 Coach: the phone build failed ($rc)" "the next run.sh tries again" || true
    fi
}
