# Spyder Foundation 0.1 — Integration 013 (Block 06)

Status: cumulative source candidate, NOT a flash-ready firmware. Previous 89 files are unchanged. No `.github/` paths in ZIP because the existing ZIP Installer rejects them. This is a read-only build/validation workflow; no partition writes, no automatic device choice. The supplied prior boot image 008 has `root_device: null` and cannot launch Shell. It is not an installation candidate.

## Build in GitHub Actions
1. Upload `spider-update.zip` to the repo root and wait for the existing ZIP Installer to succeed. It only runs Rust tests and does not build the actual GUI.
2. Copy the contents of `integration/foundation-013/spyder-foundation-arm64.yml` into `.github/workflows/spyder-foundation-arm64.yml` manually. Existing workflows unchanged. Use an account with ARM64 hosted runner access (otherwise use an ARM64 Docker Buildx environment). Run **Spyder Foundation - ARM64 RootFS 013** manually on the updated branch.
3. The job checks the 89 source files, compiles Rust and Qt, runs the existing offscreen two-app smoke, packages ext4 and validates image size, hash, fsck, marker and ARM64 binaries. No artifact if any check fails. Output `spyder-foundation-013-rootfs-REVIEW-ONLY`; download the full artifact. Offscreen rendering is not hardware validation. The Debian image and apt versions are not pinned, so builds are not bit-reproducible; package inventory is retained.

Equivalent Linux command: `python3 integration/foundation-013/release.py build-rootfs --output /tmp/spyder-rootfs-013` (Docker Buildx, e2fsprogs, native ARM64 recommended). Source-only checks: `python3 integration/foundation-013/release.py verify-sources`.

## Pair boot and rootfs
The user must first identify an explicitly approved, dedicated ext4 volume with >= 2 GiB, verified on the actual hardware. Never guess internal UFS partition or overwrite Android, EFS, PIT, bootloader, or recovery. This BSP device tree has no confirmed microSD controller, so microSD is not assumed to work. TWRP naming can differ from mainline Linux. The code accepts only an explicit partition path; it does not verify physical ownership and does not provision it.

`python3 integration/foundation-013/release.py build-pair --rootfs /path/to/export --root-device DEVICE --source /path/to/galaxy-s9plus-mainline-linux-main.zip --reference /path/to/ztos-device-samsung-starlte-main.zip --bsp /path/to/starlte-bsp-review-only.zip --output /tmp/spyder-pair-013`

Replace DEVICE only after verification. Requires the pinned original archives (hashes checked), clang/LLVM tools, make, patch, Python, e2fsprogs. Rebuilds 008 loader with explicit `spyder.root=`, checks actual embedded DT, boot size/hash, and pairs matching artifacts. Result remains REVIEW ONLY. Does not flash anything. Kernel is the existing BSP Image, not rebuilt; modules and firmware for all peripherals are not provided. Rootfs uses read-only mode and session preferences. No authenticated lockscreen, full Wi-Fi/BT/audio control or OTA.

## Physical acceptance / rollback
- Confirm known-good BOOT backup SHA, TWRP, target SM-G960F/starlte, power reliability and dedicated storage before any write. Prior BOOT backup only allows attempting restoration; actual rollback not demonstrated. Keep backups off-device; never share EFS.
- Verify Linux/PID1 and actual root mount (`SPYDER_ROOT:EXEC_INIT`), then observe real Shell and open Settings and System, navigate and return, swipe all edges, check controls and touch coordinates. Software rendering may be used for bring-up. Missing hardware features must remain unavailable.
- Hardware GPU requires actual DRM node, modes, Mesa Panfrost and frame timings. Measure real interaction, not synthetic graph. Measure RAM, CPU, thermals, watchdog, suspend/wake, stability and rollback. No physical FPS, RAM or power claims until measured.
- On failure keep TWRP and known-good stock BOOT available; do not reformat or alter other partitions. Stop if the device is overheating or power unstable.

No physical installation authorized by this archive. `release.py` never accesses device nodes. No remote repo state verified. Integration is incomplete until the RootFS build succeeds and hardware gates pass.
