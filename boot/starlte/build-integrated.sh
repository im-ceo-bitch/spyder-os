#!/usr/bin/env bash
# Build a NON-FLASHABLE kernel candidate with an embedded RAM-only Spyder init.
# Linux host only. No downloads, USB commands, sudo, or partition writes.
set -euo pipefail
[[ $# == 4 ]] || { echo 'Usage: bash boot/starlte/build-integrated.sh LINUX_TREE REVIEWED_COMMIT REVIEWED_CONFIG NEW_OUTPUT_DIR' >&2; exit 2; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
[[ $(uname -s) == Linux ]] || { echo 'Use Linux VM or CI host' >&2; exit 2; }
src=$(cd -- "$1" && pwd); commit=$2; config=$(realpath -- "$3"); out=$(realpath -m -- "$4")
[[ "$commit" =~ ^[0-9a-f]{40}$ && -f "$config" && ! -e "$out" && ! -L "$out" && "$out" != "$src" && "$out" != "$src/"* ]] || { echo 'Invalid inputs or output already exists' >&2; exit 2; }
[[ $(git -C "$src" rev-parse HEAD) == "$commit" && -z $(git -C "$src" status --porcelain --untracked-files=all) ]] || { echo 'Need exact clean reviewed source' >&2; exit 2; }
[[ -f "$src/arch/arm64/boot/dts/exynos/exynos9810-starlte.dts" && -f "$src/scripts/config" ]] || { echo 'Missing exact starlte DTS or scripts/config' >&2; exit 2; }
export ARCH=arm64 CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
for cmd in "${CROSS_COMPILE}gcc" clang ld.lld make git fdtget python3 gzip; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 2; }; done
jobs=${JOBS:-2}; [[ "$jobs" =~ ^[1-9][0-9]*$ && "$jobs" -le 8 ]] || exit 2
# Kbuild config paths containing whitespace are not portable.
[[ "$out" =~ ^[a-zA-Z0-9_./+-]+$ ]] || { echo 'Use output path without whitespace or shell metacharacters' >&2; exit 2; }
mkdir -- "$out"; mkdir "$out/build" "$out/candidate"
exec > >(tee "$out/build.log") 2>&1
python3 "$repo/boot/early/build.py" "$out/early"
gzip -dc "$out/early/initramfs.cpio.gz" > "$out/early/initramfs.cpio"
cp -- "$config" "$out/reviewed.config"
cp -- "$out/reviewed.config" "$out/build/.config"
# Use an absolute reviewed initramfs input; no external Android userspace.
bash "$src/scripts/config" --file "$out/build/.config" --enable BLK_DEV_INITRD --enable DEVTMPFS --enable PROC_FS --enable SYSFS --enable TMPFS --set-str INITRAMFS_SOURCE "$out/early/initramfs.cpio"
make -C "$src" O="$out/build" olddefconfig
# Require resolved Kconfig to actually preserve these options before expensive build.
for opt in ARM64 ARCH_EXYNOS OF BLK_DEV_INITRD DEVTMPFS PROC_FS SYSFS TMPFS; do grep -Fxq "CONFIG_${opt}=y" "$out/build/.config" || { echo "Missing resolved CONFIG_${opt}"; exit 1; }; done
grep -Fxq "CONFIG_INITRAMFS_SOURCE=\"$out/early/initramfs.cpio\"" "$out/build/.config" || { echo 'Embedded initramfs source not retained'; exit 1; }
make -C "$src" O="$out/build" -j"$jobs" Image exynos/exynos9810-starlte.dtb
cp -- "$out/build/arch/arm64/boot/Image" "$out/candidate/Image"
cp -- "$out/build/arch/arm64/boot/dts/exynos/exynos9810-starlte.dtb" "$out/candidate/starlte.dtb"
cp -- "$out/build/.config" "$out/candidate/kernel.config"
cp -- "$out/early/initramfs.cpio.gz" "$out/candidate/initramfs.cpio.gz"
python3 "$repo/tools/bsp_candidate.py" "$out/candidate" --commit "$commit"
python3 "$repo/tools/block01_bundle.py" "$out/candidate" --reviewed-config "$out/reviewed.config" --compiler "${CROSS_COMPILE}gcc"
echo 'Built review-only raw components; not a Samsung boot container. No flash authorization.'
