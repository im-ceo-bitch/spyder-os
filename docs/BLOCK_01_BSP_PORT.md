# BLOCK 01 — Exynos9810 BSP integration (build-only)

## Source provenance

The supplied S9+ ZIP comment identifies bcee6014fc2e44a4c4f1c34bca0a880d4b543ec3; the S9 ztOS ZIP comment identifies c5387d109996d2a3c246cb2ffbddae02165f672f. These are archive metadata, not independently authenticated Git commits. Both ZIPs passed CRC validation. `third_party/exynos9810/provenance.json` records the original archives' SHA-256 digests and selected source-file digests. The selected S9+ kernel code and original patch/build helpers are unchanged. Their GPL-2.0 license and attribution are preserved; the DTS declares GPL-2.0 OR BSD-3-Clause. The ztOS repository has a GPLv3 root license: its additional kernel patch code is NOT imported or applied pending file-level licensing clarification. The board identity and numeric parameters are used as hardware reference only. Firmware redistribution terms have not been verified, so no donor firmware or prebuilt binaries are included. No Ubuntu/ztOS userspace is imported. uniLoader is deferred to a separate boot-container review; no image packer or flash scripts are included.

## Kernel selection

Exact upstream Linux v7.1 commit `8cd9520d35a6c38db6567e97dd93b1f11f185dc6` (https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux.git/+/refs/tags/v7.1). This is a compatibility baseline, not a final secure release version. Keep the independently tested Linux 7.4 diagnostic and QEMU pipeline unchanged. Evaluate upstream security backports and the port's direct-register and SMC assumptions before a release.

## Build

Install `docs/ci/spyder-starlte-bsp.yml` separately as `.github/workflows/spyder-starlte-bsp.yml`. Run **Spyder OS - Starlte BSP Build** after the ZIP installer finishes. CI fetches exactly the selected Linux commit, verifies the imported driver sources, creates a disposable Git worktree, applies the S9+ Kbuild/driver changes, creates a new SM-G960F DTS candidate, embeds the original Spyder ARM64 RAM-only Runtime, resolves Kconfig and fails if required built-in options are missing. It compiles Image and DTB and checks manifests, exact compiled DT nodes and embedded runtime. The output is `starlte-bsp-review-only`, including build logs, source DT, resolved config, Image, DTB, provenance and tracked upstream source diff. No complete kernel compilation performed in the authoring environment (network unavailable, no ARM64 GCC/dtc). The pipeline has not been run in GitHub Actions yet; patch anchor or Kconfig failures are possible.

## Limitations

The generated candidate removes the S9+'s extra 2 GiB memory bank, sets SM-G960F compatible/model and uses S9 battery design parameters from the board reference. The remaining physical addresses, bootloader framebuffer, firmware reservations, PMIC settings, watchdog behavior and Samsung DTBH metadata are inherited hypotheses, not validated against G960F revision 26. The S9 adaptation script supplied by ztOS labels its target SM-G960N despite the repository's G960F README. Do not interpret this candidate as exact hardware validation. The full candidate enables UFS, GPU, DECON and touch/power/USB integration; PCIe Wi-Fi remains disabled in the DT pending correct per-board firmware provenance, while its driver is requested built-in. The donor kernel includes board-specific register writes, a watchdog/recovery magic, and an optional M3 workaround; these require review before physical boot. No donor init, Android, partition-writing tool or external OS is used. The RAM-only Spyder init does not open hardware block devices or mount physical partitions, but kernel driver probing itself may interact with hardware. The optional framebuffer DTS generation is a textual test only, not a safe boot configuration. The UFS port disables inline crypto; encrypted storage/security architecture is unresolved. The donor reports suspend and warm reboot failures; do not close BLOCK 01 or Foundation based on compile success alone.

## Next gates

1. Compile and inspect actual CI output; if Kconfig or patch anchors fail, correct against pinned source.
2. Review exact Samsung boot header, stock hardware memory/reserved map and DTBH metadata, recovery partition sizes and firmware licensing. Keep bootloader locked until owner-approved prerequisites are met, including battery replacement and verified emergency access. No automatic flash.
3. Build and review a Spyder-specific boot shim and RAM-only boot container. Verify physical boot, then each required hardware subsystem and driver separately. Replace experimental assumptions with measured device evidence.
