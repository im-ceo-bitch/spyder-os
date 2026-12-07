#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:?}; [[ -d "$out" && ! -e "$out/hardware-003" ]]
python3 platform/boot/hardware-003/test_profile.py
commit=8cd9520d35a6c38db6567e97dd93b1f11f185dc6
sudo apt-get install -y gcc binutils clang lld llvm device-tree-compiler flex bison bc libssl-dev libelf-dev dwarves zstd cpio rsync
command -v aarch64-linux-gnu-gcc >/dev/null
command -v aarch64-linux-gnu-ld >/dev/null
src="$RUNNER_TEMP/spyder-hardware-003-linux"
git init "$src"
git -C "$src" remote add origin https://github.com/torvalds/linux.git
git -C "$src" fetch --depth=1 origin "$commit"
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$commit"
export JOBS=4
bash platform/boot/hardware-003/build-kernel.sh "$src" "$RUNNER_TEMP/spyder-hardware-003-bsp"
python3 platform/boot/hardware-003/pack.py --candidate "$RUNNER_TEMP/spyder-hardware-003-bsp/candidate" --output "$RUNNER_TEMP/spyder-hardware-003-boot"
mkdir "$out/hardware-003"
cp -a "$RUNNER_TEMP/spyder-hardware-003-boot/review/." "$out/hardware-003/"
(cd "$out/hardware-003" && sha256sum -c SHA256SUMS.txt)
cp "$RUNNER_TEMP/spyder-hardware-003-bsp/candidate/kernel.config" "$out/hardware-003/"
cp "$RUNNER_TEMP/spyder-hardware-003-bsp/candidate/bsp-manifest.json" "$out/hardware-003/"
cp "$RUNNER_TEMP/spyder-hardware-003-bsp/build.log" "$out/hardware-003/"
