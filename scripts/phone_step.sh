# shellcheck shell=bash
# run.sh's phone step (sourced by it, after stamps.sh): the phone gets the app/ it changed to
# (kuhy, 2026-12-17: the phone kept the old app after a change; "then create one?").
# Only when a file under app/ changed since the last build. It goes on kuhy's app store and the
# phone installs it from there (kuhy, 2026-12-22), so none has to be attached.
# A failed deploy never stops run.sh: no stamp, so the next run tries again.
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
    begin phone
    "$REPO/scripts/phone_app.sh" || rc=$?
    if ((rc == 0)); then
        done_ phone
    else
        echo "phone deploy failed ($rc; 48 = the app store is broken: fix it); next run.sh tries again" >&2
        notify-send -a "CS2 Coach" "CS2 Coach: the phone build failed ($rc)" "the next run.sh tries again" || true
    fi
}
