# Spyder OS

Foundation 0.1 / Block 01 — integrated kernel bring-up increment; physical acceptance OPEN, not flashable.

Independent Linux-based OS, not Android/AOSP, with a reusable foundation for Spyder and Spector. First target: Samsung Galaxy S9 SM-G960F (`starlte`, Exynos 9810). Only System and Settings are in scope for 0.1. No wallet, browser, camera, AI, store, or blockchain integration yet.

## Build and inspect

Requires stable Rust (>=1.74). No third-party Cargo dependencies.

```sh
cargo fmt --all
cargo check --all-targets
cargo test --all-targets
cargo clippy --all-targets
cargo build --release
./target/release/spyder-system snapshot
python3 -m unittest discover -s tools -p 'test_*.py'
```

Linux telemetry is read-only. Other platforms and unavailable sensors return null; a desktop run is not evidence of phone performance. `snapshot-fixture ROOT` is a test interface only.

Native UI requires Qt 6.5+ Quick, QuickControls2, CMake and C++17. On a Linux development host with those dependencies:

```sh
cmake -S system/ui -B build/ui
cmake --build build/ui
cp target/release/spyder-system build/ui/
./build/ui/spyder-shell
```

On a macOS development host the shell can be compiled if Qt is installed, but Linux metrics will be unavailable. No mobile image or kernel is bundled. See `docs/ARCHITECTURE.md` and `docs/DEVICE_VALIDATION.md`.

## Read-only hardware audit (Mac + existing authorized Android)

```sh
python3 tools/device_audit.py --output starlte-audit.json
```

This does not unlock, root or flash. USB debugging must already be authorized; ADB must be installed. Share only the audit report, not a full logcat, serial number, IMEI or credentials. Do not run any flashing command from another project without an approved device-specific recovery plan.

## ARM64 laboratory image (Block 01B)

```sh
bash boot/virt/build.sh
python3 boot/virt/run.py dist/virt-arm64 --timeout 600 --log reports/virt-boot.log
```

Build requires Docker buildx with ARM64 execution; boot requires QEMU. Only a generic VM image, not Samsung firmware. See `docs/BOOTSTRAP_01B.md` for the exact gates, dependencies, decisions, and known limitations. Neither the Docker build nor QEMU boot has been verified in the authoring environment. The Galaxy S9 gate remains blocked.

## ZIP installation

The supplied repository's installer expects `spider-update.zip` at repository root and excludes `.github/`. The supplied repository already contains the active `.github/workflows/spider-upgrade.yml` workflow named Spyder OS - ZIP Installer. Do not upload to the Chain repository. Existing workflow verifies Rust but does not compile Qt or run Python tests; these require separate checks.

## Blocks 01C / 01D — candidate BSP and performance instruments

This update preserves 01A/B. It adds an offline, pinned-source kernel candidate builder, exact DTB checks, expanded read-only Android inventory, a driver validation matrix, bounded native Qt swap tracing and read-only Linux hardware / sleep / battery probes. See `docs/DEVICE_BRINGUP_01C.md` and `docs/PERFORMANCE_01D.md` for commands and evidence boundaries. No kernel binary, Samsung boot container or physical measurements are included. Flashing remains prohibited; actual hardware report received, physical Spyder OS checks outstanding. The diagnostics do not establish physical display FPS or continuous unplugged sleep. The ZIP installer still checks Rust only; Python and C++ tests have separate commands above and in the docs.

## Block 01E — early ARM64 runtime

Build a minimal standalone RAM-only diagnostic initramfs with Python, Clang and LLD: `mkdir -p dist && python3 boot/early/build.py dist/early-arm64`. No Docker or target libc required. It does not produce Samsung firmware. See `docs/EARLY_RUNTIME_01E.md` for verification, generic VM test and BLOCK 00 evidence limitations.

## Block 01 integrated build and evidence status

See `docs/BLOCK_01_STATUS.md` for the updated candidate research, integrated kernel + initramfs build, diskless QEMU smoke test, and physical blockers. No actual device kernel or flashable image is included.

## BLOCK 01 — physical target evidence and smoke build

See `docs/BLOCK_01_HARDWARE_EVIDENCE.md` for the exact captured hardware profile and the new upstream diagnostic build workflow. Full device-specific BSP and physical boot remain unverified.

## BLOCK 01 — Kernel Build 001 verified offline

The actual CI artifact has been inspected. See `docs/BLOCK_01_KERNEL_001.md` and `devices/starlte/kernel-build-001-review.json`. Use `tools/review_kernel.py` to verify manifest hashes, exact DTB identity and embedded initramfs bytes. `boot/virt/run-embedded.py` tests the very same Image on generic QEMU virt without a separate initrd. `docs/ci/spyder-kernel-boot-check.yml` retrieves the existing artifact from its original CI run; install it separately in `.github/workflows/`. Physical boot and hardware drivers remain unverified.

## BLOCK 01 — Exynos9810 BSP (build-only)

Selected licensed S9+ driver source is now vendored separately under `third_party/exynos9810/`; the S9 ztOS device layer is a hardware reference only. A pinned Linux v7.1 build candidate with the existing Spyder RAM-only runtime is described in `docs/BLOCK_01_BSP_PORT.md`. Use `docs/ci/spyder-starlte-bsp.yml` separately in `.github/workflows/`. This is NOT a flashable image and hardware testing remains open. The earlier Linux 7.4 virtual boot result is independent and unchanged.

### BSP build 001 correction

Fixed the probable TYPEC/RFKILL tristate dependency conflict exposed by the first hardware BSP CI run. The required built-in Kconfig gate remains strict and now prints requested/resolved values. Existing Starlte BSP workflow can be reused. Full kernel compilation still needs CI verification; no flashable image is produced.

### BSP Build 002 review

Hardware BSP compiled in CI; exact binary and embedded runtime verified offline. See `docs/BLOCK_01_BSP_002.md`, `devices/starlte/bsp-build-002-review.json`, and `devices/starlte/bsp-build-002-layout.json`. A proposed loader placement intersects an inherited reserved-memory range; hardware/flash gate remains closed. Optional no-rebuild generic VM check: `docs/ci/spyder-bsp-boot-check.yml`.

### BSP Build 002 virtual boot evidence

Generic QEMU virt boot of BSP 002 confirmed; see `docs/BLOCK_01_BSP_BOOT_EVIDENCE.md` and `devices/starlte/bsp-build-002-boot-evidence.json`. Alternate loader placement passes only candidate-DTB static checks. Physical gate stays closed. Optional read-only ADB report: `python3 tools/collect_boot_layout.py --output starlte-boot-layout.json`.

### BLOCK 01 — loader review increment

See [BLOCK_01_LOADER_REVIEW](docs/BLOCK_01_LOADER_REVIEW.md) for the exact BSP 002 boot-container preflight, pinned uniLoader build workflow and remaining physical gates. This increment is offline/review only; `flash_allowed` remains false.
