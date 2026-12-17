# shellcheck shell=bash
# run.sh's phone step (sourced by it, after stamps.sh): the phone gets the app/ it changed to
# (kuhy, 2026-12-17: the phone kept the old app after a change; "then create one?").
# Only when a file under app/ changed since the last install, and only with the phone on adb.
# A phone away or a failed deploy never stops run.sh: no stamp, so the next run tries again.
install_phone_app() {
    step "Phone app (release APK on the Pixel)"
    local app="$REPO/app" and="$REPO/app/android" rc=0
    # the sources only: a build rewrites android/.gradle and local.properties
    if fresh phone "$app/lib" "$and/app/src" "$and/app/build.gradle.kts" "$and/build.gradle.kts" \
        "$and/settings.gradle.kts" "$and/gradle.properties" "$and/gradle" "$app/pubspec.yaml" \
        "$app/pubspec.lock"; then
        echo "up to date"
        return
    fi
    if ! adb get-state >/dev/null 2>&1; then
        echo "the phone is not on adb: later (or scripts/phone_app.sh once it is)"
        return
    fi
    begin phone
    "$REPO/scripts/phone_app.sh" || rc=$?
    if ((rc == 0)); then
        done_ phone
    else
        echo "phone deploy failed ($rc): the phone keeps its app; next run.sh tries again" >&2
    fi
}
