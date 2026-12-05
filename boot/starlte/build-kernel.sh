#!/usr/bin/env bash
# Build a review-only ARM64 kernel candidate from a locally reviewed commit.
set -euo pipefail
if [[ $# != 4 ]]; then echo 'Usage: bash boot/starlte/build-kernel.sh LINUX_TREE COMMIT CONFIG_FILE NEW_OUTPUT_DIR' >&2; exit 2; fi
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
src=$(cd -- "$1" && pwd); commit=$2; config=$(realpath -- "$3"); out=$(realpath -m -- "$4")
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo 'Full reviewed git commit required' >&2; exit 2; }
[[ -f "$config" && ! -e "$out" && "$out" != "$src" && "$out" != "$src/"* ]] || { echo 'Need existing config and new output outside source' >&2; exit 2; }
[[ $(git -C "$src" rev-parse HEAD) == "$commit" && -z $(git -C "$src" status --porcelain --untracked-files=all) ]] || { echo 'Kernel source must be clean and exactly pinned' >&2; exit 2; }
dts=arch/arm64/boot/dts/exynos/exynos9810-starlte.dts
[[ -f "$src/$dts" ]] || { echo 'Exact starlte DTS missing' >&2; exit 2; }
export ARCH=arm64
export CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-}
command -v "${CROSS_COMPILE}gcc" >/dev/null
command -v fdtget >/dev/null
jobs=${JOBS:-2}; [[ "$jobs" =~ ^[1-9][0-9]*$ && "$jobs" -le 8 ]] || exit 2
mkdir -p -- "$out"
mkdir "$out/build" "$out/candidate"
cp -- "$config" "$out/build/.config"
make -C "$src" O="$out/build" olddefconfig
make -C "$src" O="$out/build" -j"$jobs" Image exynos/exynos9810-starlte.dtb
cp -- "$out/build/arch/arm64/boot/Image" "$out/candidate/Image"
cp -- "$out/build/arch/arm64/boot/dts/exynos/exynos9810-starlte.dtb" "$out/candidate/starlte.dtb"
cp -- "$out/build/.config" "$out/candidate/kernel.config"
python3 "$repo/tools/bsp_candidate.py" "$out/candidate" --commit "$commit"
printf 'Review-only kernel components: %s/candidate (NOT flashable)\n' "$out"
