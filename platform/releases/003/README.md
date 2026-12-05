# Platform 003 — Installation safety and crash diagnostics
Status: NO-GO for physical flashing. Scope: platform/ only. No shared CI edits, no device writes.

## Audit of available snapshots
- `starlte-bsp-review-only.zip`: Image, DTB, DTS, config, initramfs and provenance are present. Linux 7.1 BSP build is available. `spyder-bsp-002-boot-check.zip` serial.log has ordered BEGIN/PROC_OK/SYS_OK/DEV_OK/PASS/HOLD on generic QEMU, not Exynos hardware.
- `spyder-starlte-loader-review-only.zip`: 7 report/log/config files, no ELF, raw binary or container. ELF text shows one RWE LOAD, file extent 0x33bca20 vs memory extent 0x3438000; original relocator uses _start 0x80 after _head and _reloc_size. Platform 001 patch is a candidate; Platform 002 corrected full build not returned. Do not use old container.
- `starlte-boot-layout.json`: model SM-G960F/starlte; flash_locked=1; all four sizes null; device tree layout null. No actual PIT, stock RAM verification, proven restore route. BLOCK 00 reports battery Asoc 50, 3.32 V under load, unstable level. Replacement and power validation are outstanding.
- BSP DTS inherits hardware register writes, watchdog setup, recovery boot magic and panic=10 from donor. ramoops window 0xfed10000 size 0x8000, two 16 KiB zones; exact reservation and recovery readback on G960F unverified. Donor comments explicitly describe warm reboot hangs and S-Boot clearing pstore. Do not add a watchdog kicker, auto reboot, or change reserved RAM without board verification. RAM retention is not guaranteed after reset/power loss.
- Config has PSTORE/PSTORE_RAM/PSTORE_CONSOLE, S3C2410 watchdog, strict kernel/module RWX, stack protector. MODULE_SIG, KEXEC_SIG, FORTIFY_SOURCE, HARDENED_USERCOPY not set; DEBUG_FS, MAGIC_SYSRQ and KEXEC enabled. These are bring-up settings, not hardened release policy. Review dependencies and test hardening separately; no silent changes to shared build.
- Early Runtime v1 holds PID1 forever; no persistent rootfs, recovery userspace, USB diagnostics gadget service, or production shell in the boot artifact. USB/GPU/UFS drivers compiled, actual operations untested. Wi-Fi disabled in DT. Not a complete OS installation.
- Original installer targets main and spider-update.zip; actual dev/platform HEAD unavailable. Do not overwrite colleagues' files. Use a reviewed branch merge and rerun validation against current tree. No shared workflows edited.

## New candidate
`platform/boot/diagnostics/build.py --repo REPO --output NEW_DIR` compiles a separate no-libc ARM64 initramfs. It emits bounded fixed markers to console and, when accessible, /dev/kmsg, mounts pstore read-only and checks presence of records. No raw records exported, no partition writes, no automatic resets or watchdog actions. Not yet integrated into BSP 002; new kernel build and tests required. Build twice locally, archive hashes identical.

`python3 platform/recovery/crash_report.py serial.log [console-ramoops-0 ...] --output report.json` summarizes known markers/events from up to 32 regular logs (2 MiB each). Output excludes raw text and input filenames. Logs can contain personal data; inspect originals locally. This is heuristic, not proof of cause or stability. Recovery extraction must be performed using a verified recovery environment, not assumed available.

`python3 platform/recovery/install_preflight.py --layout starlte-boot-layout.json --output preflight.json` produces NO_GO and exit 2. Optional --candidate accepts a bounded ANDROID! container for digest/size review only. The tool cannot authorize flash, even with supplied positive flags. Evidence must be independently reviewed before a future install tool is designed.

## Recovery and first boot release gates
1. Obtain actual PIT with verified units, exact board memory/reservations, firmware version and KG/RMM status. Confirm model and partition targets. No repartition.
2. Replace unstable battery and validate supply; back up user data and device-specific calibration/identity securely, verify checksums and restore feasibility. Never share sensitive backups. Keep proven emergency download/recovery route; stock components only as emergency fallback, not daily OS.
3. Compile corrected loader using Platform 002 proposal (requires separate CI approval), inspect actual ELF/raw/container, verify relocation and entry, target memory and full partition fit. Check provenance and trust policy. Do not use artifacts labeled REVIEW-ONLY for flashing.
4. Prove recovery path before replacing Android; preserve BOOT/RECOVERY and hardware-critical data until recovery is demonstrated. First controlled hardware test requires owner approval after risk review. No bootloader bypass, force writes or PIT changes.
5. Test first boot, console/USB report transport, panic log survival and watchdog/reset recovery in controlled tests only after a working fallback. Stop on repeated hangs or unexpected I/O/thermal/power failures. No unattended retry loop. No automatic deep sleep until resume validated.
6. For production: signed releases and versioned manifests, recoverable update transaction and rollback strategy suited to non-A/B layout, hardening validation, GPU/display/touch/UFS/USB/thermal tests, power/suspend, stress criteria. No claim that these are implemented yet.

## Checks performed
10 new Python tests pass; actual BSP QEMU log analyzed; actual ADB JSON assessed NO_GO; ARM64 diagnostic v2 built twice byte-identically (initramfs 1990 bytes). No QEMU v2 or Samsung run, no corrected full loader compile, no real PIT or recovery test. No installed branch inspected.
Reference: https://docs.kernel.org/admin-guide/ramoops.html
