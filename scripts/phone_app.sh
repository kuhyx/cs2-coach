#!/usr/bin/env bash
# The phone app: app/ as a release APK, put on kuhy's app store for his phone (kuhy, 2026-12-17:
# "There's no script for building the phone APK ... erm, then create one?").
#
# It wraps ~/.claude/scripts/phone_deploy.sh, the one deploy of every com.kuhy.* app: a release
# build signed with the shared kuhy key (~/.android/release) onto the app store, from which the
# phone installs it as an update (the saved address and token stay). No phone has to be attached.
# run.sh runs this when app/ changed since the last build.
#
# Usage: scripts/phone_app.sh [phone_deploy.sh options]
# Exit: 0 on the store | 34 does not build | 36 no release key | 48 the store failed: fix it, rerun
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
