# Architecture / Foundation 0.1

## Approved product scope

A minimal independent OS: stable rendering, predictable resource use and power, reliable suspend and wake. Only System and Settings. Shared Linux/HAL foundation with Spector; device adaptation stays separate from product UI. Rust-first system services; C/C++ for native Qt and existing kernel/driver integration. No AOSP or Android launcher.

## Layer contracts

1. Boot and BSP: Linux LTS candidate plus verified Exynos 9810 device tree, firmware and boot integration. No selected commit or executable image yet; device-specific enablement may require a different supported kernel branch before rebasing to LTS. Do not assume upstream SoC support implies complete power/display support.
2. Linux HAL: read-only typed telemetry via procfs/sysfs; no root requirements for ordinary readable nodes, absent values represented as null. Keep kernel paths confined to HAL; do not add hardware writes through UI.
3. Power policy: pure advisory classification; no governors, voltage, clocks, charging limits, wake locks or suspend settings changed. Provisional 60/75 C thresholds apply only to advisory and are not device safety limits. Kernel thermal protection is authoritative.
4. Graphics: candidate stack DRM/KMS + Mesa Panfrost/OpenGL ES + Wayland + Qt Quick scene graph. Vulkan deferred until driver evidence; no compositor shipped in this block. Native Qt Quick shell is an engineering UI, not yet a product-quality visual baseline. Rendering pacing belongs to actual compositor/device measurements, not an animated counter.
5. System and Settings: single-process native shell with async read-only CLI bridge, five-second active polling, disabled when application loses active state. Theme is session-local; no privileged controls. This prototype architecture will migrate to a bounded native IPC service before production to avoid repeated process startup.
6. Distribution: Yocto candidate, not implemented/pinned. The machine layer, build manifest, rootfs, kernel, firmware license audit, signed update/rollback and boot artifacts remain gated. No use of Android system services in final product.

## Identity and network boundaries

No credentials or seed phrase logic in Foundation 0.1. 0.2 Native Experience; 0.3 Identity (Spyder ID/Keystore); 0.4 Network; 0.5 Communications (Inbox/Event Protocol/Push); 0.6 Ecosystem; 1.0 production gates. Integrate via explicit versioned APIs. Never write private messages, raw keys or seed phrases to blockchain. Identity, storage and message protocol choices are separate later reviews.

## Evidence and design references

- Initial Samsung Galaxy S9 / Exynos 9810 mainline patch series: https://lists.infradead.org/pipermail/linux-arm-kernel/2024-December/986348.html
- Linux sleep state semantics: https://kernel.org/doc/html/latest/admin-guide/pm/sleep-states.html
- Device power management: https://www.kernel.org/doc/html/latest/driver-api/pm/devices.html
- External recent port (different SM-G960N variant, self-reported capabilities; candidate for review, not vendored or verified): https://github.com/Zerone-Laboratories/ztos-core

## Block 01A exit and subsequent implementation

01A: compile and test Rust; build Qt shell on development Linux; collect Android read-only hardware inventory; select BSP with review. 01B: reproducible rootfs/boot path, driver enablement and recovery plan; then first authorized physical boot. 01C: compositor integration, power-management validation, long-run performance, security and recovery tests. Foundation 0.1 is complete only after physical gates and verified boot/recovery. Splitting the implementation is an engineering proposal, not a change to approved product scope.

## Block 01B development boot path

Generic ARM64 QEMU virt only: Debian trixie kernel/initramfs, ext4 root filesystem, systemd, unprivileged Rust and Qt smoke test. This is a separate laboratory target; Samsung DTB, boot chain, and firmware remain unresolved. See `BOOTSTRAP_01B.md`.

## Block 01C/D implementation boundary

A review-only raw ARM64 kernel candidate builder and exact-board DTB checker now exist. This is not a finished BSP or physical boot path. The Qt shell has explicit diagnostic-only swap tracing; Linux power/hardware probes collect read-only evidence and never grant physical release approval. See DEVICE_BRINGUP_01C.md and PERFORMANCE_01D.md. No compositor, persistent IPC, verified Samsung boot container or new hardware driver is shipped. The original performance thresholds remain goals.

## Block 01E early userspace

A separate static AArch64 `/init` provides a RAM-only filesystem probe (proc, sysfs, devtmpfs) with bounded boot markers. It has no disk mounting, hardware control, network or shell. It is a diagnostic before the Rust runtime, not a replacement production init system. See `EARLY_RUNTIME_01E.md`. No kernel or physical boot is verified.

## Block 01 integration

The starlte build path can now embed the standalone early RAM diagnostic in a reviewed kernel and inventory its raw outputs. The generic diskless VM test is separate from device verification. See BLOCK_01_STATUS.md. No new board driver or boot container is claimed.
