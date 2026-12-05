# Foundation 0.1 — Block 01B: boot laboratory

## Decision and scope

Use Debian 13 (trixie) as an ARM64 development root filesystem, with Linux, systemd, Rust and Qt 6.8 packages. This is a laboratory distribution base, not a choice to ship Debian as the final product. The generic `virt` kernel is supplied by Debian; the Samsung kernel is a separate target. The application scope is unchanged: System and Settings only.

The lab boots directly via QEMU: kernel Image + initrd -> ext4 rootfs -> systemd PID 1 -> unprivileged smoke service -> Rust snapshot and Qt software-rendered first frame -> shutdown. No network, no serial login, no root shell configured by us; no physical disks attached. QEMU uses a temporary overlay. The smoke test does not exercise actual display hardware, frame pacing, touch, GPU, suspend, charging or battery. No firmware blobs included, no phone flash images or commands.

## Mac Intel development run

Use Docker Desktop or another trusted Docker engine with buildx and ARM64 execution support (emulation on Intel). Install QEMU separately (Homebrew `brew install qemu` if Homebrew is already available). Reserve at least 10 GB free storage; ARM emulation may be slow. Stop if Docker is unsupported on the particular macOS release; a Linux ARM64 builder is an alternative. Do not install tools or change the connected phone automatically.

From repository root:

```sh
python3 -m unittest discover -s tools -p 'test_*.py' -v
bash boot/virt/build.sh
python3 boot/virt/run.py dist/virt-arm64 --verify-only
python3 boot/virt/run.py dist/virt-arm64 --timeout 600 --log reports/virt-boot.log
```

The build runs Rust tests and compiles Rust/Qt, installs runtime packages, produces `Image`, `initrd.img`, `rootfs.ext4`, `packages.tsv`, and `manifest.json`. Existing output and log paths are refused; move them aside before repeating. Build artifacts are not committed. The rootfs is a 2 GiB filesystem; not a phone partition image. Buildx will need network access for base image and packages. QEMU boot runs without guest networking. Expect `PASS` only after systemd, live RAM, unprivileged UI and frame checks succeed and QEMU shuts down normally. No boot log is supplied with this source patch.

## Build provenance

Debian suite/package versions are recorded in the manifest and package list; SHA-256 checks detect accidental corruption, not authenticity against an attacker who can replace the manifest. Base image tags and apt repositories are rolling; exact bit-for-bit reproducibility is NOT established. Before distribution: pin base digest and package snapshot, sign manifests, verify licenses/source obligations, audit dependencies, and produce reproducible build attestations. Development services and initrd are not production hardened. Build scripts have not been executed with Docker or QEMU in the authoring environment.

## Samsung Galaxy S9 (separate bring-up)

Mainline-first research candidate: Exynos 9810 / starlte upstream enablement and community ports. The 2024 patch series establishes that work exists, not that current upstream supports every component. Review exact supported kernel tree and DTB after audit; do not assume S9+ DTB compatibility. References:
- https://lkml.iu.edu/hypermail/linux/kernel/2410.3/02429.html
- https://github.com/Zerone-Laboratories/ztOS (community port, evaluate sources rather than reuse installer)
- https://www.qemu.org/docs/master/system/arm/virt.html (generic lab machine, not Exynos emulation)
- https://packages.debian.org/trixie/arm64/qt6-declarative-dev

Collect audit on authorized existing Android (read-only):

```sh
python3 tools/device_audit.py --output starlte-audit.json
python3 tools/starlte_gate.py starlte-audit.json
```

The second command ALWAYS exits 1 in this block, by design. `audit_complete` can be true while flashing remains prohibited. Reports are evidence, not attestation. Confirm exact SM-G960F, Exynos 9810, model, ABI, bootloader state; later inspect stock recovery, storage/partitions, boot format, DTB, power and firmware. Kernel commit, boot container and firmware are deliberately unresolved in `devices/starlte/bringup.json`. No physical build target is supplied yet. Physical measurements use the original acceptance procedure only after a separately approved real boot.
