#!/usr/bin/env bash
# The phone app: app/ as a release APK, installed on kuhy's Pixel 6a (kuhy, 2026-12-17:
# "There's no script for building the phone APK ... erm, then create one?").
#
# It wraps ~/.claude/scripts/phone_deploy.sh, the one deploy of every com.kuhy.* app: a release
# build signed with the shared kuhy key (~/.android/release), the signer checked before install,
# `adb install -r` only (never an uninstall, so the saved address and token stay), then the app
# opens. run.sh runs this when app/ changed since the last install and the phone is on adb.
#
# Usage: scripts/phone_app.sh [phone_deploy.sh options]
# Exit: 0 installed | 30 the phone is not on adb | 36 no release key | phone_deploy.sh's others
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
DEPLOY="${PHONE_DEPLOY:-$HOME/.claude/scripts/phone_deploy.sh}"
KEY="${RELEASE_KEY_PROPS:-$HOME/.android/release/key.properties}"
PROPS="$REPO/app/android/key.properties"  # gitignored; build.gradle.kts signs with it

if [[ ! -x $DEPLOY ]]; then
    echo "phone_app: no $DEPLOY (the shared com.kuhy.* deploy)" >&2
    exit 2
fi
if [[ ! -e $PROPS ]]; then
    if [[ ! -r $KEY ]]; then
        echo "phone_app: no release key ($KEY): a debug-signed APK would not install over his" >&2
        exit 36
    fi
    ln -s "$KEY" "$PROPS"
fi
exec "$DEPLOY" "$REPO/app" --release "$@"
