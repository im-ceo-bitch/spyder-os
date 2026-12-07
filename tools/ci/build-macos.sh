#!/usr/bin/env bash
# Stable entrypoint contract v1: bash tools/ci/build-macos.sh <absolute artifact directory>
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $# == 1 && "$1" = /* && ! -e "$1" ]] || { echo 'Expected new absolute artifact directory' >&2; exit 2; }
[[ ! -e spider-update.zip ]] || { echo 'ZIP Installer has not finished' >&2; exit 1; }
[[ $(uname -s) == Darwin ]] || exit 1
: "${RUNNER_TEMP:?RUNNER_TEMP is required}"
mkdir "$1"
bash desktop/spyder-connect-review/build-mac.sh "$RUNNER_TEMP/connect"
ditto -c -k --keepParent "$RUNNER_TEMP/connect/Spyder Connect.app" "$1/Spyder-Connect-REVIEW.zip"
test -s "$1/Spyder-Connect-REVIEW.zip"
