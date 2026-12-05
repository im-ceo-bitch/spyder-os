# BLOCK 01 — hardware evidence and upstream smoke build

Status: **OPEN.** BLOCK 00 full archive now received; no need to repeat ADB collection. The sanitized hardware profile in `devices/starlte/hardware-baseline.json` records the observed board revision, bootloader, partition aliases, battery estimate, display and CPU layout. Hashes link it to the supplied archive and selected raw observations. The original archive and raw logs are not copied into this repository. These are Android observations, not functional Spyder OS measurements. Partition sizes, actual GPT/PIT, KG/RMM and firmware provenance remain unverified. No partition alias authorizes a write.

## Kernel direction

- First experiment: build upstream Linux with the exact SM-G960F DTS, RAM-only initramfs, simpledrm/framebuffer console and GPIO input. This is a diagnostic build, not the final BSP. Upstream alone does not establish UFS, touch, USB, GPU, charging or suspend.
- Continue modern kernel driver work using the S9+ and G960N community port sources after source review, licensing and pinning. Do not apply board-specific power/clock settings from another model without checking regulator and board differences. Old 4.9 is a hardware reference only. The source candidates and reported commits are recorded in `devices/starlte/source-candidates.json`; no external tree has been downloaded locally or approved as a release kernel.
- uniLoader is a separate candidate boot shim. Its reported commit is recorded, not yet built/reviewed. A real boot container and documented emergency access remain required before physical boot.

## Actual build on a Linux host

Install aarch64-linux-gnu GCC/binutils, clang, lld, dtc/fdtget, make, flex, bison, bc, libssl-dev, libelf-dev, dwarves, zstd, cpio, rsync and Python. Obtain a clean Linux source tree at an independently reviewed commit. Then:

```sh
bash boot/starlte/build-smoke.sh /path/to/linux FULL_COMMIT "$PWD/dist/starlte-smoke"
```

The script generates Kconfig from modern arm64 defconfig, enables display/input/console and core facilities, verifies the resolved config and embeds the previously implemented static Spyder init. It stops on missing symbols, mismatched source, wrong DT compatible, compiler failure or manifest mismatch. It does not make a Samsung boot image.

For a Mac Intel without Linux tools, a standalone manual GitHub Actions workflow is provided at `docs/ci/spyder-kernel-smoke.yml`. The existing ZIP installer excludes `.github/`, so copy that file to `.github/workflows/spyder-kernel-smoke.yml` separately. It fetches the exact upstream SHA recorded in the BLOCK 00 report (not independently resolved in this environment), runs the build on Linux and returns artifacts/logs; no USB/flash steps. This workflow has not been run here. A build failure must be reported, not interpreted as physical boot success. No device diagnostics or secrets should be uploaded to CI.

## Next gate

Bring back the CI artifact or its failure log, not another BLOCK 00 report. Review the raw Image/DTB, then obtain and review the boot shim and device-specific driver sources. Before any physical flashing: replace degraded battery, check KG/RMM and OEM state with owner, verify partition sizes and preserve device-specific calibration/identity partitions and emergency boot access. Permanent installation is Spyder OS; no return to Android is planned. Recovery is for safe Spyder development, not an Android product requirement. No A/B layout may be assumed. BLOCK 01 stays OPEN until physical boot and agreed hardware checks pass.
