# Platform Engineering 004 — reproducible boot candidate review

**NO GO / no flash authorization.** Platform-only additive package. Historical source base `b6624cbae88cc4ea473567afa0026880ad585676`; current dev/platform HEAD unknown. No changes to CI, Core, Experience, or shared paths. Installer alias `spider-update.zip` is recognized by the previous main-only installer, which does not ensure branch isolation. Review/apply on dev/platform after checking the branch and dependency hashes; do not blindly apply on main.

## Changes and verification

- Explicit NOLOAD BSS/stack patch, applied after release 001 bounded relocation patch. LLVM LLD initially placed .stack in the file, giving 54755328 raw bytes versus 54249696 copied bytes. After correction these lengths match at 54249696. No writable+executable ELF LOAD segment remains; this is ELF metadata, not runtime memory protection with MMU off.
- Local LLVM builder verifies pinned ZIPs, reviewed source inventory, patch application and required Kconfig settings, builds loader, reuses exact BSP002, and invokes existing container/relocation validators plus a new independent ELF/embedded payload validator.
- Two fresh source builds on the same host and LLVM 17.0.0 yielded identical raw, ELF and container SHA-256. No physical boot performed. The container is 54558736 bytes; published 55 MiB BOOT budget leaves 3112944 bytes, but this is a reference, not measured PIT capacity.
- 19 boot, 10 recovery, 8 firmware and 113 legacy Python tests passed (150 total, including 7 new). No claim of physical fault injection, full kernel rebuild, full repo tests, or new QEMU run.
- The container embeds original BSP002 with Early Runtime HOLD. Platform003 crash runtime is not embedded, and there is no full rootfs, Settings/System, or verified USB diagnostic export yet. Do not describe this as an installable Foundation OS.

## Reproduction on Linux (not required from owner now)

Run `python3 platform/boot/build_local_review_004.py --source /path/to/galaxy-s9plus-mainline-linux-main.zip --reference /path/to/ztos-device-samsung-starlte-main.zip --bsp /path/to/starlte-bsp-review-only.zip --output /new/path` in a checked-out repo with releases 001 and 002 and the previous tools. Requires LLVM 17-compatible AArch64 backend, LLD, llvm-objcopy/ar, GNU make, patch, readelf, gzip, Python 3.9+. Exact input hashes enforced. No network, no phone access. Upstream GPL notices and source retained in source archives; changes in patches retain upstream license. The independent builder is reviewed on the available historical snapshot, not current dev/platform.

## Remaining hardware gates

See physical-readiness.json. Confirm reliable power first. Read actual PIT through Download Mode without writes, inspect KG/RMM/OEM status and reconcile sizes/units with known layout. Verify stock memory reservations and physical source load address; current DTS reference is not authoritative. Preserve unique EFS/calibration/keys and verified emergency restore route; no repartition, no erase, no BL/DTB/DTBO writes or automatic unlock. The first controlled boot will be a diagnostic experiment, not replacement of all Android partitions. Keep recovery intact until validated. After physical boot, verify on-device logs and recovery behavior before further installation. Do not relock a custom-boot device or bypass FRP/KG/RMM.
