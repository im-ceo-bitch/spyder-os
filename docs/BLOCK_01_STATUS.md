# BLOCK 01 — Kernel & Hardware: integrated bring-up tooling

Status: **software increment delivered; physical block remains OPEN**. This is not an installable firmware and no driver was ported or hardware tested in this increment.

## Hardware evidence and decisions

The full six-file BLOCK 00 archive has now been inspected. The observed SM-G960F, hardware revision 26, Exynos 9810, locked bootloader, OEM unlock disabled, Knox bit 0 and estimated battery capacity ~50% are recorded in devices/starlte/hardware-baseline.json. The battery estimate is not a calibrated measurement. See BLOCK_01_HARDWARE_EVIDENCE.md for updated next steps. Do not unlock, flash or run battery stress tests until the battery and recoverability are addressed.

Mainline is the preferred long-term path; vendor 4.9 is a reference, not an approved release kernel. Contemporary community ports offer promising hardware enablement, but are not automatically compatible with this unit:

- https://github.com/SheroAbi/galaxy-s9plus-mainline-linux — S9+ SM-G965F, reports Exynos 9810 UFS, DRM/display, GPU, CPU frequency, PCIe Wi-Fi and USB drivers. Suspend remains disabled because M3 cores fail to resume. Board-specific settings are not transferable without review.
- https://github.com/Zerone-Laboratories/ztos-core — S9 SM-G960N, reports adaptation of the above port to starlte, UFS, GPU, display, input and charging. Reports no reliable deep suspend. It also retains vendor partitions for some peripherals; this does not mean Spyder requires Android userspace.
- https://lists.openwall.net/linux-kernel/2024/10/23/1813 — upstream Exynos9810 and exact G960F DTS submission.
- https://github.com/philipplinux/s9-postmarketos — legacy downstream 4.9 G960F reference; not an approved security baseline.

These are source-reported capabilities, not local results. No external source or firmware was imported. Git network access in this build environment failed DNS resolution; no candidate commit hash is invented. Do not build a community tip blindly: obtain source, review licenses, pin exact commits/configs, check board differences (memory, panel, charger, regulators, firmware) and verify uniLoader/boot-container requirements. The existing upstream-only DTS is not sufficient evidence of functional drivers. No vendor Android UI, Android framework or AOSP is planned.

## Integrated candidate build (Linux x86-64 VM/CI or native Linux)

Input: a clean, independently reviewed Linux tree with exact starlte DTS, full 40-digit reviewed commit hash, reviewed Kconfig. Install the host build dependencies for the selected source: GCC ARM64 cross toolchain, binutils, Clang/LLD, make, Python 3, dtc/fdtget, flex/bison, ELF/OpenSSL development headers and any additional tree requirements. Use a non-existing output directory with no spaces. This script never downloads, flashes, unlocks or connects to USB.

```sh
bash boot/starlte/build-integrated.sh /path/to/linux FULL_REVIEWED_COMMIT /path/to/reviewed.config /path/to/new-output
python3 tools/block01_bundle.py /path/to/new-output/candidate --verify
```

The pipeline builds the static ARM64 early runtime, embeds an uncompressed newc archive into the kernel via CONFIG_INITRAMFS_SOURCE, resolves and checks Kconfig, builds Image and exact DTB, and inventories raw files with hashes and compiler version. It retains build.log, original reviewed config and resolved config. The inventory verifies bytes, not signatures, origin, actual hardware function or independent extraction of embedded initramfs from Image. Output is not a Samsung boot container. Build pipeline syntax and refusal paths tested; full real kernel build is not run here.

## ARM64 diskless boot test (generic QEMU only)

Provide a separately obtained generic ARM64 virt-compatible Linux Image with PL011 console, initrd, proc, sysfs and devtmpfs built in, and gzip initrd support. Do not use a starlte kernel for this test. Install QEMU on your host.

```sh
mkdir -p dist
python3 boot/early/build.py dist/early-arm64
python3 boot/virt/run-early.py /path/to/generic/Image dist/early-arm64 --log dist/early-boot.log --timeout 180
```

The runner validates archive hash and ARM64 magic, starts a diskless VM without networking, detects the ordered early-runtime markers, retains bounded serial output and terminates QEMU on success or timeout. A successful virtual run does not validate Samsung drivers. The runtime's new SPYDER_HW markers indicate observed nonempty sysfs device classes, not actual functional drivers. NET_PRESENT can indicate loopback only, BLOCK_PRESENT is not UFS proof, DRM_PRESENT is not GPU acceleration. UNOBSERVED is not proof of absence. No storage device nodes are opened, no partition mounted, no device configuration changed. The existing early PASS marker is only proc/sys/dev setup.

## Gate to close BLOCK 01

1. BLOCK 00 reports received; exact partition sizes and KG/RMM remain unknown. Resolve battery issue.
2. Review and pin a board-specific kernel + config, firmware manifests and boot shim. Build actual ARM64 Image, DTB and initramfs, retain logs and hashes.
3. Verify generic VM boot and review device-specific boot path, protected partitions, emergency access and known-good Spyder recovery strategy. Preserving device recovery options is necessary even if Android will never be used again.
4. After separate owner authorization and safe preparation, test physical boot. Verify early console, RAM, UFS, USB, display, input, GPU, Wi-Fi, thermal sensors and charging. No writes to unknown partitions. Record each result, including unavailable features and failures.
5. Only close BLOCK 01 after agreed physical hardware acceptance. Deep-sleep optimization and full stress validation remain later milestones; nonfunctional suspend is an explicit blocker for Foundation release.

## Validation performed in this environment

- 62 Python unit tests passed (including integration manifest tamper/refusal tests and QEMU log parser tests, using fixtures where stated).
- ARM64 early init real cross-build with Clang 17/LLD; ELF64 ET_EXEC AArch64, no dynamic interpreter, no W+X segment; init 3536 bytes; compressed initramfs 1722 bytes. Determinism verified by existing test.
- Existing C++17 frame trace test passed.
- Shell syntax and missing argument path checked.
- Rust, Qt, QEMU, actual kernel build, Samsung boot container, physical device drivers: NOT RUN. Rust, QEMU and ARM64 GCC not installed in this environment; kernel sources unavailable.

## Update: real Kernel Build 001 received

The first CI smoke build succeeded and has been reviewed independently. The built-in archive has now been located and byte-compared after gzip decompression. See `BLOCK_01_KERNEL_001.md` for authoritative updated evidence and the new no-rebuild generic QEMU test. The earlier statements about absence of a compiled kernel and independent embedded-archive verification are historical. Hardware acceptance stays OPEN.
