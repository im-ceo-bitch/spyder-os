#!/usr/bin/env bash
# Stable entrypoint contract v1: bash tools/ci/build-arm64.sh <absolute artifact directory>
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $# == 1 && "$1" = /* && ! -e "$1" ]] || { echo 'Expected new absolute artifact directory' >&2; exit 2; }
out=$1
: "${RUNNER_TEMP:?RUNNER_TEMP is required}" "${GITHUB_SHA:?GITHUB_SHA is required}" "${GITHUB_RUN_NUMBER:?GITHUB_RUN_NUMBER is required}" "${GITHUB_RUN_ATTEMPT:?GITHUB_RUN_ATTEMPT is required}"
[[ $(uname -m) == aarch64 ]] || { echo 'Native ARM64 runner required' >&2; exit 1; }
[[ ! -e spider-update.zip ]] || { echo 'Wait for ZIP Installer to commit the update and remove spider-update.zip, then rerun.' >&2; exit 1; }
export PYTHONDONTWRITEBYTECODE=1 LIBGL_ALWAYS_SOFTWARE=1
phase() {
  local label=$1; shift
  printf '::group::%s\n' "$label"
  "$@"
  printf '::endgroup::\n'
}
phase 'Restore historical audit inputs (disposable checkout only)' python3 tools/ci/restore-history.py
phase 'Installation 016 host contract tests' /usr/bin/python3 -m unittest discover -s integration/install-016/tests -v
phase 'Install dependencies' bash tools/ci/prepare-arm64.sh
phase 'Historical and source integrity' bash tools/ci/audit.sh
phase 'Compile and test core' bash tools/ci/compile-core.sh
phase 'Compile and test activation' bash tools/ci/compile-activation.sh
phase 'Runtime and graphics smoke tests' bash tools/ci/smoke.sh
# Build hardware separately before the costly RootFS assembly. Never emit
# a partial or falsely successful release artifact if any kernel fails.
hardware_out="$RUNNER_TEMP/spyder-hardware-candidates"
mkdir "$hardware_out"
phase 'Build Hardware 005, 006, 007, 013, 014 and 015 kernel candidates' bash tools/ci/build-hardware-005.sh "$hardware_out"
phase 'Assemble and verify ARM64 RootFS' bash tools/ci/package-rootfs.sh "$out"
for variant in 005 006 007 013 014 015; do
  mv "$hardware_out/hardware-$variant" "$out/"
done
rmdir "$hardware_out"
phase 'Final artifact verification' /usr/bin/python3 tools/ci/verify-artifact.py "$out"
phase 'Release 009 inventory' /usr/bin/python3 updates/release-009/release.py inventory "$out"
install -m644 updates/release-009/release.py "$out/release-review.py"
install -m644 updates/release-009/recovery_backup.py "$out/recovery-backup.py"
install -m644 updates/release-009/README.ru.md "$out/RELEASE-009.ru.md"
install -m644 integration/hardware-011/preflight.py "$out/preflight-011.py"
install -m644 integration/hardware-011/README.ru.md "$out/HARDWARE-011.ru.md"
install -m644 integration/hardware-012/prepare.py "$out/prepare-012.py"
install -m644 integration/hardware-012/README.ru.md "$out/HARDWARE-012.ru.md"
install -m644 integration/display-013/README.ru.md "$out/DISPLAY-013.ru.md"
install -m644 integration/display-013/collect-panel.sh "$out/collect-panel-013.sh"
install -m644 integration/cpu-014/README.ru.md "$out/CPU-014.ru.md"
install -m644 integration/sleep-015/README.ru.md "$out/SLEEP-015.ru.md"
phase 'Installation 016 contract' /usr/bin/python3 integration/install-016/contract.py "$out"
mkdir "$out/installation-016"
install -m644 integration/install-016/contract.py "$out/installation-016/contract016.py"
install -m644 integration/install-016/prepare_install.py "$out/installation-016/prepare_install.py"
install -m644 integration/hardware-011/preflight.py "$out/installation-016/preflight_011.py"
install -m644 updates/release-009/recovery_backup.py "$out/installation-016/recovery_backup.py"
install -m644 integration/hardware-012/prepare.py "$out/installation-016/prepare_012.py"
install -m644 integration/install-016/README.ru.md "$out/INSTALLATION-016.ru.md"
printf 'ARM64 REVIEW artifact ready: %s\n' "$out"
