#!/usr/bin/env bash
# Upstream framebuffer/console smoke candidate only. No download, USB or flash.
set -euo pipefail
[[ $# == 3 ]] || { echo 'Usage: bash boot/starlte/build-smoke.sh LINUX_TREE COMMIT NEW_OUTPUT_DIR' >&2; exit 2; }
[[ $(uname -s) == Linux ]] || { echo 'Linux build host required' >&2; exit 2; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
src=$(cd -- "$1" && pwd); commit=$2; out=$(realpath -m -- "$3")
[[ "$commit" =~ ^[0-9a-f]{40}$ && ! -e "$out" && ! -L "$out" && "$out" != "$src" && "$out" != "$src/"* ]] || { echo 'Invalid source or output' >&2; exit 2; }
[[ $(git -C "$src" rev-parse HEAD) == "$commit" && -z $(git -C "$src" status --porcelain --untracked-files=all) ]] || { echo 'Need clean pinned kernel source' >&2; exit 2; }
[[ -f "$src/arch/arm64/boot/dts/exynos/exynos9810-starlte.dts" && -f "$src/scripts/config" ]] || { echo 'Missing exact board DTS or Kconfig tools' >&2; exit 2; }
export ARCH=arm64 CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
for cmd in "${CROSS_COMPILE}gcc" make git python3 clang ld.lld fdtget gzip; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 2; }; done
mkdir -p -- "$(dirname "$out")"
tmp=$(mktemp -d "$(dirname "$out")/.smoke-config.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
make -C "$src" O="$tmp" defconfig
# Do not use the old Android 4.9 configuration as a modern Kconfig.
opts=(ARCH_EXYNOS OF BLK_DEV_INITRD DEVTMPFS PROC_FS SYSFS TMPFS PRINTK TTY VT VT_CONSOLE FB DRM DRM_SIMPLEDRM DRM_FBDEV_EMULATION FRAMEBUFFER_CONSOLE INPUT INPUT_EVDEV INPUT_KEYBOARD KEYBOARD_GPIO GPIO_CDEV)
for opt in "${opts[@]}"; do bash "$src/scripts/config" --file "$tmp/.config" --enable "$opt"; done
make -C "$src" O="$tmp" olddefconfig
for opt in "${opts[@]}"; do grep -Fxq "CONFIG_${opt}=y" "$tmp/.config" || { echo "Smoke config unresolved: CONFIG_${opt}"; exit 1; }; done
bash "$repo/boot/starlte/build-integrated.sh" "$src" "$commit" "$tmp/.config" "$out"
for opt in "${opts[@]}"; do grep -Fxq "CONFIG_${opt}=y" "$out/candidate/kernel.config" || { echo "Final smoke config lost CONFIG_${opt}"; exit 1; }; done
python3 "$repo/tools/block01_bundle.py" "$out/candidate" --verify
printf '%s\n' 'Raw upstream diagnostic candidate only; no device boot container or driver validation.'
