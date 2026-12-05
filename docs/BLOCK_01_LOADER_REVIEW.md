# BLOCK 01 — Starlte loader and boot container, review increment

Physical acceptance remains OPEN. This increment is not an installation image. It retains the exact previously built and generic-QEMU-booted BSP 002 (Linux 7.1). No rebuilding of Linux, Android userspace, firmware blobs, root, flashing, PIT changes or device commands are part of this increment.

## Actual local evidence

- `devices/starlte/boot-layout-observation.json`: ADB identified SM-G960F/starlte, `flash_locked=1`. BOOT/RECOVERY/DTB/DTBO sizes and live DT layout are null. Access-denied is not zero bytes or a failed USB connection.
- `devices/starlte/boot-container-preflight.json`: recomputed from the original BSP 002 files, their reviewed config, and the user-supplied ztOS archive. Reference image SHA-256 `3bef07a451c7f0986abd0322db77b2a6a4de62def783ec5a98c094cb68a67441`; header page 2048, legacy image ID verified, DTBH v2 with one Exynos 9810 rev26–255 entry. This reference is a third-party image, not the user's stock boot image, and contains no full RAM bank inventory. Some fixed reservations differ (e.g. RKP ends at 0xb1800000 in the reference versus 0xb1000000 in the candidate); several reference reservations have no fixed `reg`. Do not treat either as a complete live RAM map or modify the reservations automatically.
- The existing kernel extent at 0x90000000 overlaps candidate S-Boot log space. The alternative 0x92000000 passes static checks against both files' explicitly listed fixed reservations; this is NOT a physical address approval.
- LineageOS `BoardConfigCommon.mk` (`lineage-17.1`, https://github.com/LineageOS/android_device_samsung_universal9810-common/blob/lineage-17.1/BoardConfigCommon.mk) lists BOOT 57,671,680 and RECOVERY 68,149,248 bytes (55 and 65 MiB). They are public reference limits, not measurements on this phone. The current uncompressed container lower bound is 54,476,816 bytes before adding the loader's own code/alignment. This leaves **at most** 3,194,864 bytes before the published BOOT limit, not an actual free-space measurement.
- Factory firmware metadata candidate: SM-G960F / CAC / G960FXXUHFVG4, CSC G960FOXMHFVB4 (https://samfw.com/firmware/SM-G960F/CAC/G960FXXUHFVG4). The exact firmware/PIT has not been downloaded or verified. No sector-unit assumption or partition-size substitution is made.

## New workflow

1. Install the cumulative `spider-update.zip` and wait for the ZIP Installer to complete before adding the workflow (avoid branch push races). Copy `docs/ci/spyder-starlte-loader-review.yml` to `.github/workflows/spyder-starlte-loader-review.yml` separately.
2. Run **Spyder OS - Starlte Loader Review** on main. It downloads the exact BSP artifact from run 47517189334; fetches the pinned donor commits; verifies 269 uniLoader source file digests and the original ztOS reference SHA-256. Only the starlte payload placement is changed in the copied defconfig, as an offline experiment. It builds uniLoader with GCC, parses its ELF to check exact embedded Image and DTB, compares raw loader bytes, checks full relocation and destination spans against candidate and reference fixed reservations, assembles a legacy container, verifies a byte-for-byte payload roundtrip and the published size hint.
3. The ephemeral runner creates a review-only `.bin`, **does not upload it**, and publishes only source/build metadata, ELF listing and JSON reports. Send the resulting `spyder-starlte-loader-review-only.zip` (and logs if failed). This workflow has not yet run; local GNU AArch64 GCC/binutils are unavailable. Synthetic fixtures test the parser and packer, not the physical loader.

## Licensing / provenance

Upstream uniLoader source: https://github.com/SheroAbi/galaxy-s9plus-mainline-linux at `bcee6014fc2e44a4c4f1c34bca0a880d4b543ec3`, `bootloader/uniLoader`; GPL-2.0 with upstream notices. Manifest in `devices/starlte/uniloader-source.json` preserves source identity and exact inventory from the supplied archive. Source stays at the original location; CI makes a disposable copy and records its modified defconfig. Reference only: https://github.com/Zerone-Laboratories/ztos-device-samsung-starlte at `c5387d109996d2a3c246cb2ffbddae02165f672f`, `prebuilts/boot/ztos-starlte-boot.img`. No prebuilt ztOS binary/firmware or reference DTBH is included in the Spyder repository update. Future distribution of loader/boot binaries requires corresponding source and separate license review of the outer DTBH.

## Remaining gates

- Actual PIT/partition bytes; complete SM-G960F RAM map including firmware reservations and physical S-Boot load address (legacy header addresses are not confirmation of this). Loader relocates the entire runtime extent including BSS/stack; source extent and overlap must also be checked on actual hardware. Dynamic reservations remain unresolved. Verify FDT buffer handoff alignment and boot CPU state on hardware.
- Review loader compilation, output size and memory report. Secure boot / lock is NOT addressed by a legacy image ID or trailer. No unlock/bypass code is included.
- Resolve unreliable battery, verify supported OEM unlock and recovery path, obtain explicit approval before any device writes. Physical driver and suspend tests remain open. First experimental physical boot is not the same as installation of Foundation 0.1.
