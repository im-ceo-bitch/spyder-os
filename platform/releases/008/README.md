# BLOCK 01 / Platform 008 — Native Boot & Hardware

Base snapshot `286442639ccbcf657801fe85a8e9bfb3b77cede4`; target branch `dev/platform`. The actual remote HEAD is not checked. All additions under `platform/`. No shared build, application, Core, Experience or CI files modified. No deletion. Install the source delta using the existing ZIP installer (its fixed accepted name is `spider-update.zip`). Keep work from other branches; check paths before merging.

## Evidence and repairs
Candidate 007 was written to BOOT, the uniLoader banner and `S9P handoff` were seen on the real S9. This confirms execution of uniLoader, not Linux or Qt. The S-Boot journal showed the boot image verification buffer at 0x80137800, stock FDT at 0x8a000000 and dummy ramdisk at 0x89000000. The actual initial execution address is still unknown. The old relocated ELF covered 0x87000000–0x8a438000 and intersected both stock destinations. This is a potential defect, not a proven root cause. New link address 0x85000000 avoids those observed windows with the current artifact. Preserve the original BOOT backup and TWRP.

The new handoff patch rejects unsupported EL/MMU/endianness before relocation, validates source/destination bounds and overlap, masks interrupts, cleans to PoC, records the observed entry address, refuses failed FDT fixups, packs the FDT, checks Linux Image header/placement, verifies kernel and initrd copies, and records separate handoff milestones. A refusal before framebuffer initialization may be silent. No blind MMU/secure-world changes. The corrected DTB additionally limits the final low RAM bank to the observed TWRP end (0xff800000 exclusive) while retaining the Platform 006 RKP fix. Firmware/DMA ownership and the intentionally inherited ramoops carve-out need hardware review.

## Build
The exact source/reference/BSP ZIP inputs are hash pinned in the existing `platform/boot/build_local_review_004.py`. On Linux with clang, ld.lld, llvm-ar, llvm-objcopy, make, patch, readelf and Python 3, run:

```
python3 platform/boot/native-008/build_candidate.py \
  --source galaxy-s9plus-mainline-linux-main.zip \
  --reference ztos-device-samsung-starlte-main.zip \
  --bsp starlte-bsp-review-only.zip \
  --output /tmp/spyder-native-008-review
```

Default image remains a review-only boot candidate. It reuses the existing ARM64 BSP Image, not a new Linux build, and embeds the newly built standalone PID1 in the external initramfs. This init mounts pseudo-filesystems, emits `SPYDER008:PID1_ALIVE` to available console/kmsg, and records class presence (not functional success). It does not start a shell or mutate physical partitions by default. Linux external initramfs replaces the built-in `/init` when supported; hardware execution still needs validation.

## Root filesystem and interface launch contract
Qt runtime cannot fit in the remaining ~3 MiB of BOOT. A separate dedicated ext4 root filesystem is necessary. The new platform-only Docker recipe builds the *existing* shell and HAL (not a UI redesign), packages an ARM64 rootfs, starts the shell via systemd under unprivileged `spyder`, keeps logs bounded in volatile storage, and supports explicitly selected LinuxFB or EGLFS. LinuxFB uses software rendering and is not evidence of GPU acceleration. EGLFS requires prior physical driver validation. The later Experience integration must register its QML modules in the main CMake project; this release intentionally does not modify that common project.

```
docker buildx build --platform linux/arm64 \
  -f platform/boot/native-008/rootfs/Dockerfile \
  --output type=local,dest=/tmp/spyder-rootfs-review .
```

This recipe was not run in the available environment (no Docker, no ARM64 Qt dependency sysroot). ARM64 packages, firmware, matching kernel modules, full Experience and actual systemd boot remain unverified. No rootfs binary is included in either archive. The default BOOT candidate has no `spyder.root=` argument. An explicitly selected `/dev/mmcblkNpM` or `/dev/sdXN` dedicated ext4 volume can be set at build time using `--root-device`; never guess it or use a stock/Android partition automatically. PID1 checks a RootFS identity marker and mounts read-only with journal replay disabled before switching root. This marker is not a cryptographic trust mechanism; verified signed rootfs and device authorization are outstanding. No production partition selection or flash authorization is provided.

## Physical acceptance (pending)
- `SOURCE`, `GUARD_OK`, `COPY_OK`, followed by independent Linux and `PID1_ALIVE` evidence.
- Read-only UFS, verified dedicated rootfs mounting and launch of actual shell; real framebuffer or DRM display and input events; physical USB enumeration/diagnostic transport (not implemented here).
- Functional GPU, clocks, thermals, power, suspend/resume, Wi-Fi, audio and BT tests, not just Kconfig presence. Modules/firmware missing from this release; no hardware guarantees. Stable battery and preserved Recovery required.
- First build of entire UI and physical boot are not completed. Do not label the block as physically closed or this image as production firmware.

## Tests
150 existing Python tests (113 tools, 19 boot, 8 firmware, 10 recovery); 12 new Python regressions; 14 C parser cases; two independent clean LLVM builds identical in ELF, BOOT container, external initramfs and DTB; shell syntax and Python syntax checked. No runtime QEMU, Docker, Rust/Qt build or phone tests performed in this turn.
