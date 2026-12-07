#!/usr/bin/env bash
# Review-only port compilation, no Android rootfs, no firmware blobs, no flashing.
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: build-bsp.sh CLEAN_LINUX_7_1 NEW_OUTPUT_DIR' >&2; exit 2; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
src=$(cd -- "$1" && pwd); out=$(realpath -m -- "$2")
commit=8cd9520d35a6c38db6567e97dd93b1f11f185dc6
[[ $(uname -s) == Linux && ! -e "$out" && ! -L "$out" && "$out" != "$src" && "$out" != "$src/"* && "$out" =~ ^[a-zA-Z0-9_./+-]+$ ]] || { echo 'Invalid build environment or output' >&2; exit 2; }
[[ $(git -C "$src" rev-parse HEAD) == "$commit" && -z $(git -C "$src" status --porcelain --untracked-files=all) ]] || { echo 'Require clean pinned Linux v7.1' >&2; exit 2; }
export ARCH=arm64 CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-} LC_ALL=C
for cmd in "${CROSS_COMPILE}gcc" clang ld.lld make git fdtget python3 gzip; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 2; }; done
jobs=${JOBS:-2}; [[ "$jobs" =~ ^[1-8]$ ]] || exit 2
python3 "$repo/tools/bsp_vendor.py" --verify
export SPYDER_HW_VARIANT=${SPYDER_HW_VARIANT:-005}
mkdir -p "$(dirname "$out")"; mkdir "$out"; mkdir "$out/build" "$out/candidate"
exec > >(tee "$out/build.log") 2>&1
# Modify a disposable worktree, never the supplied clean checkout.
git -C "$src" worktree add --detach "$out/source" "$commit"
trap 'git -C "$src" worktree remove --force "$out/source" || true' EXIT
work=$out/source; vendor=$repo/third_party/exynos9810
BUILD="$out" BUILD_IMG= bash "$vendor/scripts/build/apply_drivers.sh" "$work"
python3 "$repo/platform/boot/hardware-005/harden-acpm.py" "$work/drivers/soc/samsung/s9p-acpm.c" "$work/drivers/cpufreq/s9p-cpufreq.c"
if [[ "$SPYDER_HW_VARIANT" == 007 ]]; then
  python3 "$repo/platform/boot/hardware-005/limit-gpu.py" "$work/drivers/soc/samsung/s9p-g3d.c"
fi
if [[ "$SPYDER_HW_VARIANT" == 013 ]]; then
  python3 "$repo/platform/boot/display-013/harden-decon.py" "$work/drivers/gpu/drm/s9p/s9p-decon.c"
fi
if [[ "$SPYDER_HW_VARIANT" == 014 ]]; then
  python3 "$repo/platform/boot/cpu-014/harden-cpufreq.py" "$work/drivers/cpufreq/s9p-cpufreq.c"
  install -m644 "$repo/platform/boot/cpu-014/spyder-wfi.c" "$work/drivers/cpuidle/spyder-wfi.c"
  printf '\nobj-$(CONFIG_CPU_IDLE) += spyder-wfi.o\n' >> "$work/drivers/cpuidle/Makefile"
fi
dts=$work/arch/arm64/boot/dts/exynos/exynos9810-starlte.dts
# Replace existing starlte target (already registered by upstream).
rm -- "$dts"
python3 "$repo/platform/boot/hardware-005/profile.py" derive "$vendor/src/mainline-dts/exynos9810-star2lte.dts" "$dts"
cp "$dts" "$out/candidate/starlte.dts"
python3 "$repo/platform/boot/native-022/build_init.py" --repo "$repo" --output "$out/early"
gzip -dc "$out/early/initramfs.cpio.gz" > "$out/early/initramfs.cpio"
make -C "$work" O="$out/build" defconfig
cfg() { bash "$work/scripts/config" --file "$out/build/.config" "$@"; }
# Explicit dependency chain; no blanket removal of kernel security features.
read -ra required <<< "$(python3 "$repo/platform/boot/hardware-005/profile.py" required)"
read -ra disabled <<< "$(python3 "$repo/platform/boot/hardware-005/profile.py" disabled)"
# Keep generic arm64 security settings; trim unrelated SoC families used in defconfig.
for opt in ARCH_ACTIONS ARCH_AIROHA ARCH_SUNXI ARCH_ALPINE ARCH_APPLE ARCH_BCM ARCH_BCM2835 ARCH_BCMBCA ARCH_BRCMSTB ARCH_BERLIN ARCH_EXYNOSAUTOV9 ARCH_HISI ARCH_MEDIATEK ARCH_MESON ARCH_MXC ARCH_QCOM ARCH_ROCKCHIP ARCH_TEGRA ARCH_VEXPRESS ARCH_XGENE ARCH_ZYNQMP; do cfg --disable "$opt"; done
for opt in TYPEC DRM_SIMPLEDRM USB_DWC3_HOST USB_DWC3_DUAL_ROLE SCSI_UFS_CRYPTO DEVMEM USB_CONFIGFS_MASS_STORAGE; do cfg --disable "$opt"; done
for opt in ARM64_VA_BITS_48 ARM64_PA_BITS_48 MFD_SIMPLE_MFD_I2C BATTERY_MAX1720X DRM_KMS_HELPER DRM_GEM_DMA_HELPER PSTORE_CONSOLE EXT4_FS; do cfg --enable "$opt"; done
for opt in "${required[@]}"; do cfg --enable "$opt"; done
for opt in "${disabled[@]}"; do cfg --disable "$opt"; done
cfg --set-str INITRAMFS_SOURCE "$out/early/initramfs.cpio"
cfg --set-str EXTRA_FIRMWARE ''
cfg --disable LOCALVERSION_AUTO
cfg --set-str LOCALVERSION "-spyder-$(python3 "$repo/platform/boot/hardware-005/profile.py" name)"
# Avoid forcing the donor's command line: no watchdog changes or auto suspend in userspace.
cfg --disable CMDLINE_FORCE
cp "$out/build/.config" "$out/requested.config"
make -C "$work" O="$out/build" olddefconfig
cp "$out/build/.config" "$out/reviewed.config"
# Keep a strict gate: no built-in driver may silently become a module.
python3 "$repo/tools/bsp_kconfig.py" "$out/requested.config" "$out/reviewed.config" \
  --required "${required[@]}" ARM64_VA_BITS_48 ARM64_PA_BITS_48 \
  --disabled "${disabled[@]}" --watch TYPEC
grep -Fxq "CONFIG_INITRAMFS_SOURCE=\"$out/early/initramfs.cpio\"" "$out/build/.config"
# Resolve and validate DT before the expensive Image build. This is a real
# Kconfig/DTC check, not a synthetic configuration fixture.
make -C "$work" O="$out/build" -j"$jobs" exynos/exynos9810-starlte.dtb
python3 "$repo/platform/boot/hardware-005/profile.py" verify "$out/build/.config" "$out/build/arch/arm64/boot/dts/exynos/exynos9810-starlte.dtb"
if [[ ${SPYDER_PREFLIGHT_ONLY:-0} == 1 ]]; then
  echo "Hardware $SPYDER_HW_VARIANT Kconfig and DT preflight passed"
  exit 0
fi
make -C "$work" O="$out/build" -j"$jobs" Image
cp "$out/build/arch/arm64/boot/Image" "$out/candidate/Image"
cp "$out/build/arch/arm64/boot/dts/exynos/exynos9810-starlte.dtb" "$out/candidate/starlte.dtb"
cp "$out/build/.config" "$out/candidate/kernel.config"
cp "$out/early/initramfs.cpio.gz" "$out/candidate/initramfs.cpio.gz"
python3 "$repo/tools/bsp_candidate.py" "$out/candidate" --commit "$commit"

python3 "$repo/platform/boot/hardware-005/profile.py" verify "$out/candidate/kernel.config" "$out/candidate/starlte.dtb"
# Include changes to upstream tracked files, and the separately hashed donor source inventory.
git -C "$work" diff --binary > "$out/kernel-tracked-changes.patch"
cp "$repo/third_party/exynos9810/provenance.json" "$out/candidate/vendor-provenance.json"
sha256sum "$work/drivers/soc/samsung/s9p-acpm.c" "$work/drivers/cpufreq/s9p-cpufreq.c" "$work/drivers/soc/samsung/s9p-g3d.c" > "$out/candidate/patched-drivers.sha256"
if [[ "$SPYDER_HW_VARIANT" == 013 ]]; then
  sha256sum "$work/drivers/gpu/drm/s9p/s9p-decon.c" >> "$out/candidate/patched-drivers.sha256"
fi
if [[ "$SPYDER_HW_VARIANT" == 014 ]]; then
  test -s "$out/build/drivers/cpuidle/spyder-wfi.o"
  sha256sum "$work/drivers/cpuidle/spyder-wfi.c" >> "$out/candidate/patched-drivers.sha256"
fi
echo 'Hardware review candidate. No permission to flash.' 
