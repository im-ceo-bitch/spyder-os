# BLOCK 01 — Kernel Build 001 offline review

This review supersedes earlier statements that no kernel had been built or the embedded archive had not been independently extracted. It does not approve a release kernel or permit flashing.

- GitHub Actions run 47511946877, artifact 15929827490, `starlte-kernel-smoke-review-only.zip`.
- Actual build: Linux 7.4.0-rc5-g28a23309c8e4, pinned upstream commit 28a23309c8e40d651faf4cc3cc9b71458a11b987, GCC 13.3.0.
- All ZIP members CRC verified; both manifest inventories and reviewed configuration digest verified. This is integrity evidence, not independently authenticated source provenance.
- ARM64 Image 53,897,728 bytes, declared memory size 54,722,560 bytes. DTB 11,283 bytes; exact `samsung,starlte`, `samsung,exynos9810` compatible and Samsung Galaxy S9 (SM-G960F) model. Eight CPU nodes, GPIO keys, memory and simple framebuffer; no UFS, GPU, USB controller, touch or Wi-Fi node. Presence is not a functional test.
- Embedded gzip newc archive found at byte offset 36,725,768. Its decompressed 4,608 bytes match the standalone archive exactly. Validated static AArch64 PID 1 ELF and deterministic expected newc layout. No Android runtime included in this archive.
- Panfrost and BRCMFMAC are configured as modules, but no modules are in this artifact. UFS and USB Exynos options are built in; this alone does not implement the absent board devices.

## Next test: boot the exact Image on generic QEMU virt

Install `docs/ci/spyder-kernel-boot-check.yml` in `.github/workflows/` after applying the repository ZIP. Manually start `Spyder OS - Kernel Boot Check`. It downloads the previous run's artifact, checks pinned component hashes and independent extraction, then runs the same Image without supplying an external initrd or Samsung DTB. The virtual machine has no disk, NIC or physical device passthrough. It requires ordered SPYDER_EARLY serial markers through HOLD. The upload step retains the evidence even when a test fails. The original artifact must still be available to this repository and the Actions token must have read access.

For offline inspection:

```sh
python3 tools/review_kernel.py /path/to/starlte-smoke/candidate --reviewed-config /path/to/starlte-smoke/reviewed.config --output review.json
```

For an installed QEMU on a supported host, using the same extracted artifact:

```sh
python3 boot/virt/run-embedded.py /path/to/starlte-smoke/candidate --reviewed-config /path/to/starlte-smoke/reviewed.config --log serial.log --timeout 300
```

QEMU execution and the new CI workflow have not been run in the authoring environment. Even a successful virtual boot would only prove generic ARM64 early userspace execution, not SM-G960F boot or driver functionality. The next hardware BSP must include reviewed exact board clock/power/reset and peripheral bindings and functional tests; current source candidates remain unapproved. Do not flash this artifact. Battery replacement, bootloader access, boot container format, partition sizes and emergency recovery remain unresolved hardware gates.
