# Block 01E — RAM-only ARM64 early userspace

## Scope and rationale

The owner supplied a summary of BLOCK 00: SM-G960F/Exynos 9810, locked bootloader, OEM unlock off, untouched Knox, reported severely degraded battery (approximately 50% estimated capacity, voltage sag). The original six reports and exact kernel source revisions have not been supplied here. These are reported observations, not independently verified audit records. Do not unlock or flash; replace the battery before physical power validation or flashing. Existing device gates remain closed.

The summary also reports substantial mainline driver gaps and broader vendor 4.9 hardware support. This is a BSP research lead, not a decision to adopt 4.9: exact sources, license, patch provenance, security maintenance and hardware support must be reviewed first. Mainline-first remains the long-term policy. A vendor-derived development BSP may be considered separately; do not equate hardware enablement with security or release readiness.

01E adds a small standalone early-userspace diagnostic independent of Debian, systemd, Android, Qt and persistent storage. It does not replace the existing `virt` laboratory or Rust runtime. Linux executes `/init` as PID 1 from an initramfs (see https://docs.kernel.org/filesystems/ramfs-rootfs-initramfs.html). The new probe mounts proc/sysfs read-only and devtmpfs, verifies three readable nodes, prints ordered boot markers and holds without periodic hardware polling. No shell, network, partition mounts, charger/clock modifications, firmware, automatic reboot or recovery commands. A pass proves only these initial filesystem operations, not drivers, performance or physical boot. No Samsung boot container is generated.

## Build (Mac Intel or Linux)

Requires Python 3, LLVM Clang targeting AArch64 Linux, and LLD on PATH. No target sysroot, libc, Cargo, Docker or root privileges are required. The compiler's `--target` is explicit. On Mac, use a full LLVM installation with LLD rather than assuming Apple Clang can link Linux ELF. If using Homebrew, `brew install llvm lld` and put their bin directories on PATH. Use the existing installed tools if available.

```sh
mkdir -p dist
python3 boot/early/build.py dist/early-arm64
python3 -m unittest discover -s tools -p 'test_*.py' -v
```

Outputs: `init` (static AArch64 ELF executable), `initramfs.cpio.gz` (RAM-only archive), `manifest.json` (hashes, compiler, explicit non-flashable status). Existing output is refused. Source and same-toolchain archive builds are deterministic in tested environment, not a cross-toolchain reproducibility or authenticity guarantee.

## Optional generic VM smoke (not a Samsung test)

Requires QEMU ARM64 and a trusted generic ARM64 Linux kernel with built-in `CONFIG_BLK_DEV_INITRD`, `CONFIG_RD_GZIP`, `CONFIG_BINFMT_ELF`, `CONFIG_PROC_FS`, `CONFIG_SYSFS`, `CONFIG_DEVTMPFS` and PL011 console. For example use `dist/virt-arm64/Image` only after successfully building the existing 01B VM target. The raw starlte candidate is NOT a QEMU virt kernel.

```sh
qemu-system-aarch64 -machine virt -cpu cortex-a57 -accel tcg \
  -m 256 -smp 1 -kernel dist/virt-arm64/Image \
  -initrd dist/early-arm64/initramfs.cpio.gz \
  -append 'console=ttyAMA0 rdinit=/init' -nic none \
  -display none -monitor none -serial stdio -no-reboot
```

Expected ordered lines: `SPYDER_EARLY:BEGIN v1`, `PROC_OK`, `SYS_OK`, `DEV_OK`, `PASS`, `HOLD` (all with `SPYDER_EARLY:` prefix). Stop QEMU manually with Ctrl-C after HOLD or on failure/timeout. There is no automatic shutdown or success inference. No VM disks or physical phone devices are attached. Retain actual console logs. An early PASS cannot replace the 01B full userland boot test.

## Validation and boundaries

The authoring environment compiled the real ARM64 ELF with Clang 17/LLD, inspected program headers using readelf, and listed the archive independently using GNU cpio. Python tests check ELF rejection paths, archive layout, deterministic output and real cross-compilation where tools exist. The source patch contains no executable binaries. No kernel source, generic ARM64 kernel, QEMU, Rust or Qt toolchain was available for additional runtime tests. Neither VM execution nor physical hardware boot has been demonstrated. No flash permission is changed. No automatic transition to BLOCK 02.

Next: receive sanitized BLOCK 00 source reports, review exact BSP commits and firmware/recovery inventory, run 01B/01E generic VM boots, then prepare separate first-boot plan for verified device and replacement battery.
