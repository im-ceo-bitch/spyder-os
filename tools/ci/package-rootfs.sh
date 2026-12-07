#!/usr/bin/env bash
set -euo pipefail
docker buildx version
bash integration/activation-001/build-rootfs.sh "$1"
mv "$RUNNER_TEMP/major-review" "$1/review"
printf 'commit=%s\nrun=%s\nattempt=%s\n' "$GITHUB_SHA" "$GITHUB_RUN_NUMBER" "$GITHUB_RUN_ATTEMPT" > "$1/build-info.txt"
