# Spyder OS

Foundation 0.1 / Block 01B — ARM64 laboratory boot infrastructure, not a flashable operating system.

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

The supplied repository's installer expects `spider-update.zip` at repository root and excludes `.github/`. Before uploading, manually rename `.github/workflows/spider-upgrade.yml.txt` to `.github/workflows/spider-upgrade.yml` in GitHub (if not already done). Its inherited display name mentions Spider Chain; it can be renamed separately. Do not upload to the Chain repository. Existing workflow verifies Rust but does not compile Qt or run Python tests; these require separate checks.

## Blocks 01C / 01D — candidate BSP and performance instruments

This update preserves 01A/B. It adds an offline, pinned-source kernel candidate builder, exact DTB checks, expanded read-only Android inventory, a driver validation matrix, bounded native Qt swap tracing and read-only Linux hardware / sleep / battery probes. See `docs/DEVICE_BRINGUP_01C.md` and `docs/PERFORMANCE_01D.md` for commands and evidence boundaries. No kernel binary, Samsung boot container or physical measurements are included. Flashing remains prohibited; actual hardware report is still required. The diagnostics do not establish physical display FPS or continuous unplugged sleep. The ZIP installer still checks Rust only; Python and C++ tests have separate commands above and in the docs.
