#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:?}; [[ -d "$out" && ! -e "$out/hardware-005" && ! -e "$out/hardware-006" && ! -e "$out/hardware-007" && ! -e "$out/hardware-013" && ! -e "$out/hardware-014" && ! -e "$out/hardware-015" ]]
commit=8cd9520d35a6c38db6567e97dd93b1f11f185dc6
sudo apt-get install -y gcc binutils clang lld llvm device-tree-compiler flex bison bc libssl-dev libelf-dev dwarves zstd cpio rsync
command -v aarch64-linux-gnu-gcc >/dev/null
command -v aarch64-linux-gnu-ld >/dev/null
src="$RUNNER_TEMP/spyder-hardware-005-linux"
git init "$src"
git -C "$src" remote add origin https://github.com/torvalds/linux.git
git -C "$src" fetch --depth=1 origin "$commit"
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$commit"
export JOBS=4
# Check all six actual resolved configs and compiled DTBs before compiling
# any full kernel. Keep strict failure semantics, aggregate profile failures.
failed=()
for variant in 005 006 007 013 014 015; do
  export SPYDER_HW_VARIANT=$variant
  python3 platform/boot/hardware-005/test_profile.py
  preflight="$RUNNER_TEMP/spyder-hardware-$variant-preflight"
  if SPYDER_PREFLIGHT_ONLY=1 bash platform/boot/hardware-005/build-kernel.sh "$src" "$preflight"; then
    rm -rf -- "$preflight/build"
  else
    failed+=("$variant")
  fi
done
if ((${#failed[@]})); then
  printf '::error::Hardware Kconfig/DT preflight failed: %s\n' "${failed[*]}" >&2
  exit 1
fi
for variant in 005 006 007 013 014 015; do
  export SPYDER_HW_VARIANT=$variant
  work="$RUNNER_TEMP/spyder-hardware-$variant-bsp"
  boot="$RUNNER_TEMP/spyder-hardware-$variant-boot"
  bash platform/boot/hardware-005/build-kernel.sh "$src" "$work"
  python3 platform/boot/hardware-005/pack.py --candidate "$work/candidate" --output "$boot"
  dest="$out/hardware-$variant"; mkdir "$dest"
  cp -a "$boot/review/." "$dest/"
  cp "$work/candidate/kernel.config" "$work/candidate/bsp-manifest.json" "$work/candidate/patched-drivers.sha256" "$work/candidate/starlte.dts" "$work/build.log" "$dest/"
  (cd "$dest" && sha256sum -c SHA256SUMS.txt && sha256sum kernel.config bsp-manifest.json patched-drivers.sha256 starlte.dts build.log >> SHA256SUMS.txt)
  # Preserve results, reclaim multi-GiB kernel build tree before the next profile.
  rm -rf "$work/build"
done
