# Spyder Platform Engineering 001 — review-only

Target branch: dev/platform. Foundation 0.1 / BLOCK 01. This is an additive package; it does not alter the existing kernel, build scripts, workflows, system APIs, compositor, UI, runtime or any file outside platform/. No images, partition writes, device commands, unlock actions or recovery modifications are included.

## Base and merge gate
The only verified Spyder Git commit associated with an available source archive is b6624cbae88cc4ea473567afa0026880ad585676 (ZIP comment of spyder-os-main 3.zip). The later cumulative spider-update.zip is available and is used as additional source evidence, but its Git HEAD is not encoded in that archive. Remote repository/branch access failed in the current environment; dev/platform HEAD and current main are NOT verified. This is a review package, not approved for automatic installation or merge. Reconcile the manifest with the actual branch HEAD and check absent destination paths and dependency hashes first. No force pushes. The old installer only accepts spider-update.zip on main; do not rename this package or use that installer.

## Relocation defect and candidate
The original assembly uses ADR _start for the source, the linked _start for the destination, and _reloc_size measured from _reloc_start (head) through the end of stack. The actual ELF shows _start at head + 128. On the copy branch the interval therefore extends 505440 bytes beyond PT_LOAD file data and 128 bytes beyond PT_LOAD memory. The earlier 505312 figure compared sizes alone and did not account for the start offset. This is a static finding, not evidence of an observed physical crash.

boot/patches/uniloader-bounded-relocation.review.patch is a candidate overlay for the pinned third-party uniLoader source, not applied to the active pipeline. Copies from head, bounds initialized file span, refuses overlapping source/destination or overflow, handles a short tail, synchronizes caches before transferring to linked _start. BSS is still initialized by upstream startup code. GOT/GOT.PLT placed explicitly before the file-end symbol. Original upstream notices remain in context; patch is GPL-2.0 compatible with the original files. Full GNU linker/objcopy validation must prove `_reloc_file_size` equals raw file length and validate section order and alignment. Cache maintenance and EL/MMU assumptions, actual source address, physical memory map, overlap and RWX remain open. A failed overlap check intentionally stops rather than risking corruption. Do not flash this candidate.

## Offline checks
From repo root, after review:
```
python3 -m unittest discover -s platform/boot -v
python3 -m unittest discover -s platform/firmware -v
python3 platform/boot/relocation_audit.py /path/to/loader-elf.txt
python3 platform/firmware/pit_review.py /path/to/file.pit
```
PIT reader returns raw entries and flags duplicates/missing entries; it never guesses sector size or approves flashing. A matching stock PIT from CSC plus board/variant and block-unit evidence is required. Preserve stock firmware reference for emergency recovery even though Android will not be used as the everyday OS.

## Remaining gates
1. Confirm real repository base, branch and agreed integration approach; no shared CI edits without separate approval.
2. Review actual stock PIT and verify partition capacities, stock DTB/DTBO, RAM map and S-Boot source load address. Check candidate against the AArch64 boot protocol (https://www.kernel.org/doc/html/v6.8/arch/arm64/booting.html).
3. Compile full pinned loader with candidate in isolated build and inspect raw, ELF and container; independently validate placement, MMU/cache state and handoff.
4. Confirm battery reliability, owner-authorized unlock requirements, backup and tested emergency recovery before any device write. Actual ADB report still says flash_locked=1 and flash_allowed=false.
5. Physical first boot then UFS read-only, display, GPU, input, thermal, power, USB and later peripheral validation. No BLOCK 01 completion claim until hardware gates are passed.

PIT format reference: https://github.com/benjamin-dobell/heimdall/blob/master/libpit/source/libpit.h (header and entry sizes), https://github.com/Benjamin-Dobell/Heimdall/blob/master/libpit/source/libpit.cpp (offsets). No external tool required to run Python checks.
