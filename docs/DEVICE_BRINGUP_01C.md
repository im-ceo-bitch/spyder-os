# Block 01C — Device bring-up: candidate tooling, not physical enablement

Target remains the proposed Galaxy S9 SM-G960F / starlte / Exynos 9810. No Android audit was supplied with the update. The actual handset variant, bootloader, partition layout and recovery status are unknown. Do not unlock or flash.

## Source decision

Mainline Linux first. Upstream has `arch/arm64/boot/dts/exynos/exynos9810-starlte.dts` (exact board compatible). The upstream DTS describes a simple framebuffer; it is not evidence of a fully working native display, storage, GPU or power stack. Community S9+ (SM-G965F) and S9 (SM-G960N) ports are research candidates only. No code, blobs, voltage tables or firmware from those ports were imported. Review source licenses and exact commits, then validate the correct hardware revision. No pinned kernel commit or device defconfig has been approved yet.

References: `devices/starlte/driver-matrix.json`. The driver matrix enumerates work that still requires physical evidence, not finished drivers.

## Repeatable review-only build

On an isolated Linux development machine, install git, make, GCC cross toolchain for aarch64, binutils, dtc/fdtget, flex, bison, OpenSSL and ELF development packages and any requirements of the reviewed tree. Supply a clean local Linux source checkout at the full approved commit and a reviewed configuration for that commit. The tool does not fetch or apply external code. The output directory must not exist:

```
bash boot/starlte/build-kernel.sh /path/to/linux FULL_40_HEX_COMMIT /path/to/reviewed.config /path/to/new-output
```

`Image`, `starlte.dtb`, `kernel.config` and `bsp-manifest.json` are raw components. The checker verifies ARM64 magic, exact device-tree compatible via fdtget, a minimal set of built-in configuration options and SHA-256 inventory. This is not an authenticity signature, a verified boot chain, a flashable Samsung container or a proof that drivers work. Build logs and full dependency versions must be retained separately. No image has been built in the authoring environment.

## Audit and first physical boot gates

On the Mac with Android still running and one already authorized ADB connection:

```
python3 tools/device_audit.py --output starlte-audit.json
python3 tools/starlte_gate.py starlte-audit.json
```

The gate deliberately exits nonzero even on a matching audit. It cannot approve flashing. Review exact variant, partition names, bootloader/verified boot, stock restore artifacts and firmware provenance; confirm recoverability and data backup. Only then design a device-specific initramfs, boot container and rootfs mounting scheme. Generic QEMU rootfs remains laboratory-only. The physical flash gate must stay closed until separately authorized. No device write or unlock command is included.
