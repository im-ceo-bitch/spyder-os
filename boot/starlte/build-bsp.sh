#!/usr/bin/env bash
# Review-only port compilation, no Android rootfs, no firmware blobs, no flashing.
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: build-bsp.sh CLEAN_LINUX_7_1 NEW_OUTPUT_DIR' >&2; exit 2; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
src=$(cd -- "$1" && pwd); out=$(realpath -m -- "$2")
commit=8cd9520d35a6c38db6567e97dd93b1f11f185dc6
[[ $(uname -s) == Linux && ! -e "$out" && ! -L "$out" && "$out" != "$src" && "$out" != "$src/"* && "$out" =~ ^[a-zA-Z0-9_./+-]+$ ]] || { echo 'Invalid build environment or output' >&2; exit 2; }
[[ $(git -C "$src" rev-parse HEAD) == "$commit" && -z $(git -C "$src" status --porcelain --untracked-files=all) ]] || { echo 'Require clean pinned Linux v7.1' >&2; exit 2; }
export ARCH=arm64 CROSS_COMPILE=${CROSS_COMPILE:-aarch64-linux-gnu-} LC_ALL=C
for cmd in "${CROSS_COMPILE}gcc" clang ld.lld make git fdtget python3 gzip; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 2; }; done
jobs=${JOBS:-2}; [[ "$jobs" =~ ^[1-8]$ ]] || exit 2
python3 "$repo/tools/bsp_vendor.py" --verify
mkdir -p "$(dirname "$out")"; mkdir "$out"; mkdir "$out/build" "$out/candidate"
exec > >(tee "$out/build.log") 2>&1
# Modify a disposable worktree, never the supplied clean checkout.
git -C "$src" worktree add --detach "$out/source" "$commit"
trap 'git -C "$src" worktree remove --force "$out/source" || true' EXIT
work=$out/source; vendor=$repo/third_party/exynos9810
BUILD="$out" BUILD_IMG= bash "$vendor/scripts/build/apply_drivers.sh" "$work"
dts=$work/arch/arm64/boot/dts/exynos/exynos9810-starlte.dts
# Replace existing starlte target (already registered by upstream).
rm -- "$dts"
python3 "$repo/boot/starlte/derive-bsp-dts.py" "$vendor/src/mainline-dts/exynos9810-star2lte.dts" "$dts"
cp "$dts" "$out/candidate/starlte.dts"
python3 "$repo/boot/early/build.py" "$out/early"
gzip -dc "$out/early/initramfs.cpio.gz" > "$out/early/initramfs.cpio"
make -C "$work" O="$out/build" defconfig
cfg() { bash "$work/scripts/config" --file "$out/build/.config" "$@"; }
# Explicit dependency chain; no blanket removal of kernel security features.
required=(ARM64 ARCH_EXYNOS OF BLK_DEV_INITRD DEVTMPFS PROC_FS SYSFS TMPFS INITRAMFS_COMPRESSION_GZIP PRINTK TTY VT VT_CONSOLE FB DRM DRM_EXYNOS_BOOTFB DRM_FBDEV_EMULATION FRAMEBUFFER_CONSOLE SYSFB_SIMPLEFB INPUT INPUT_EVDEV KEYBOARD_GPIO PINCTRL_EXYNOS EXYNOS_PMU DMA_CMA SCSI BLK_DEV_SD SCSI_UFSHCD SCSI_UFSHCD_PLATFORM SCSI_UFS_EXYNOS9810 I2C I2C_EXYNOS5 REGMAP_I2C REGMAP_IRQ MFD_MAX77705 CHARGER_MAX77705 BATTERY_MAX17042 POWER_SUPPLY INPUT_TOUCHSCREEN TOUCHSCREEN_S6SY761 S9P_ACPM CPU_FREQ ARM_S9P_CPUFREQ DRM_PANFROST DRM_S9P_DECON USB USB_GADGET USB_DWC3 USB_DWC3_GADGET GENERIC_PHY PHY_EXYNOS5_USBDRD PCI PCIE_DW_HOST PCIE_EXYNOS9810 NET NETDEVICES WIRELESS WLAN WLAN_VENDOR_BROADCOM RFKILL CFG80211 BRCMFMAC BRCMFMAC_PCIE WATCHDOG S3C2410_WATCHDOG PSTORE PSTORE_RAM)
# USB PHY depends on TYPEC || !TYPEC; TYPEC=m caps the PHY at m.
# The donor uses the dedicated MAX77705 MUIC and no generic Type-C stack.
# RFKILL must be built in for built-in CFG80211 and BRCMFMAC.
# These choices follow the port's 48-bit address requirements. SCSI crypto is
# not enabled by this port; never interpret that as secure data at rest.
for opt in TYPEC ARM64_VA_BITS_52 ARM64_PA_BITS_52 DRM_SIMPLEDRM USB_DWC3_HOST USB_DWC3_DUAL_ROLE SCSI_UFS_CRYPTO DEVMEM USB_CONFIGFS_MASS_STORAGE; do cfg --disable "$opt"; done
for opt in ARM64_VA_BITS_48 ARM64_PA_BITS_48 CPU_FREQ_GOV_SCHEDUTIL CPU_FREQ_DEFAULT_GOV_SCHEDUTIL MFD_SIMPLE_MFD_I2C BATTERY_MAX1720X IOMMU_SUPPORT IOMMU_IO_PGTABLE_LPAE ARM_MALI_LPAE DRM_KMS_HELPER DRM_GEM_DMA_HELPER DRM_GEM_SHMEM_HELPER USB_CONFIGFS USB_LIBCOMPOSITE USB_U_SERIAL USB_F_ACM USB_CONFIGFS_ACM USB_U_ETHER USB_F_NCM USB_CONFIGFS_NCM WIRELESS PCI_MSI PCIE_DW BRCMUTIL PSTORE_CONSOLE EXT4_FS; do cfg --enable "$opt"; done
for opt in "${required[@]}"; do cfg --enable "$opt"; done
cfg --set-str INITRAMFS_SOURCE "$out/early/initramfs.cpio"
cfg --set-str EXTRA_FIRMWARE ''
cfg --disable LOCALVERSION_AUTO
cfg --set-str LOCALVERSION '-spyder-bsp-review-g8cd9520d35a6'
# Avoid forcing the donor's command line: no watchdog changes or auto suspend in userspace.
cfg --disable CMDLINE_FORCE
cp "$out/build/.config" "$out/requested.config"
make -C "$work" O="$out/build" olddefconfig
cp "$out/build/.config" "$out/reviewed.config"
# Keep a strict gate: no built-in driver may silently become a module.
python3 "$repo/tools/bsp_kconfig.py" "$out/requested.config" "$out/reviewed.config" \
  --required "${required[@]}" ARM64_VA_BITS_48 ARM64_PA_BITS_48 \
  --disabled TYPEC --watch TYPEC RFKILL CFG80211 BRCMFMAC PHY_EXYNOS5_USBDRD BRCMFMAC_PCIE
grep -Fxq "CONFIG_INITRAMFS_SOURCE=\"$out/early/initramfs.cpio\"" "$out/build/.config"
make -C "$work" O="$out/build" -j"$jobs" Image exynos/exynos9810-starlte.dtb
cp "$out/build/arch/arm64/boot/Image" "$out/candidate/Image"
cp "$out/build/arch/arm64/boot/dts/exynos/exynos9810-starlte.dtb" "$out/candidate/starlte.dtb"
cp "$out/build/.config" "$out/candidate/kernel.config"
cp "$out/early/initramfs.cpio.gz" "$out/candidate/initramfs.cpio.gz"
python3 "$repo/tools/bsp_candidate.py" "$out/candidate" --commit "$commit"
python3 "$repo/tools/block01_bundle.py" "$out/candidate" --reviewed-config "$out/reviewed.config" --compiler "${CROSS_COMPILE}gcc"
python3 "$repo/tools/bsp_vendor.py" --report "$out/candidate"
# Include changes to upstream tracked files, and the separately hashed donor source inventory.
git -C "$work" diff --binary > "$out/kernel-tracked-changes.patch"
cp "$repo/third_party/exynos9810/provenance.json" "$out/candidate/vendor-provenance.json"
echo 'BSP build-only candidate. No boot container, no firmware, no permission to flash.'
