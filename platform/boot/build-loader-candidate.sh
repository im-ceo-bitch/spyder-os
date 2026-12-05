#!/usr/bin/env bash
# Compile a pinned upstream shim with the Platform 001 relocation candidate around the exact previously tested BSP. No device IO.
set -euo pipefail
[[ $# == 4 ]] || { echo 'Usage: build-loader-candidate.sh UPSTREAM_CHECKOUT BSP_CANDIDATE REFERENCE NEW_OUTPUT' >&2; exit 2; }
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source=$(cd -- "$1" && pwd); candidate=$(cd -- "$2" && pwd); reference=$(realpath -- "$3"); out=$(realpath -m -- "$4")
commit=bcee6014fc2e44a4c4f1c34bca0a880d4b543ec3
[[ $(uname -s) == Linux && ! -e "$out" && ! -L "$out" && "$out" =~ ^[a-zA-Z0-9_./+-]+$ && "$out" != "$source" && "$out" != "$source/"* && "$out" != "$candidate" && "$out" != "$candidate/"* ]] || { echo 'Invalid build output' >&2; exit 2; }
[[ $(git -C "$source" rev-parse HEAD) == "$commit" && -z $(git -C "$source" status --porcelain --untracked-files=all) ]] || { echo 'Require clean pinned upstream checkout' >&2; exit 2; }
for c in patch aarch64-linux-gnu-gcc aarch64-linux-gnu-ld aarch64-linux-gnu-objcopy make python3; do command -v "$c" >/dev/null || { echo "Missing $c" >&2; exit 2; }; done
mkdir -p -- "$(dirname "$out")"; mkdir -- "$out"
python3 "$repo/tools/starlte_boot_container.py" "$candidate" --reviewed-config "$candidate/../reviewed.config" --reference "$reference" --output "$out/preflight"
# Compare complete source inventory to uploaded, inspected archive before copying.
python3 - "$repo" "$source/bootloader/uniLoader" <<'PY'
import hashlib, json, sys
from pathlib import Path
root=Path(sys.argv[2]); expected=json.loads((Path(sys.argv[1])/'devices/starlte/uniloader-source.json').read_text())['files']
actual={}
for p in sorted(root.rglob('*')):
    if p.is_symlink(): raise SystemExit('Symlink in loader source')
    if p.is_file(): actual[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
if actual!=expected:
    missing=sorted(set(expected)-set(actual)); extra=sorted(set(actual)-set(expected)); changed=sorted(k for k in set(expected)&set(actual) if actual[k]!=expected[k])
    raise SystemExit(f'Loader source mismatch: missing={missing}; extra={extra}; changed={changed}')
PY
stage="$out/source"
cp -a -- "$source/bootloader/uniLoader" "$stage"
reloc_patch="$repo/platform/boot/patches/uniloader-bounded-relocation.review.patch"
test "$(sha256sum "$reloc_patch" | cut -d' ' -f1)" = be4f9f06ffb6a8ec2e20d86ca3cd79ee4e94c55048f54746a46f4bb7f8a25395
patch --directory "$stage" -p1 --fuzz=0 --batch --forward < "$reloc_patch"

cp -- "$candidate/Image" "$stage/blob/Image"
cp -- "$candidate/starlte.dtb" "$stage/blob/dtb"
python3 - "$stage" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]); p=s/'configs/starlte_defconfig'; text=p.read_text()
old='CONFIG_PAYLOAD_ENTRY=0x90000000'; new='CONFIG_PAYLOAD_ENTRY=0x92000000'
if text.count(old)!=1: raise SystemExit('Unexpected starlte defconfig')
(s/'configs/spyder_starlte_review_defconfig').write_text(text.replace(old,new))
(s/'blob/ramdisk').write_bytes(bytes.fromhex('1f8b080000000000000303000000000000000000'))
PY
jobs=${JOBS:-2}; [[ "$jobs" =~ ^[1-8]$ ]] || exit 2
(
    cd "$stage"
    export LC_ALL=C
    make ARCH=aarch64 CROSS_COMPILE=aarch64-linux-gnu- spyder_starlte_review_defconfig
    for setting in CONFIG_POSITION_INDEPENDENT=y CONFIG_EXYNOS_9810=y CONFIG_SAMSUNG_STARLTE=y CONFIG_TEXT_BASE=0x87000000 CONFIG_PAYLOAD_ENTRY=0x92000000 CONFIG_RAMDISK_ENTRY=0x84000000 CONFIG_LIBFDT=y; do
        grep -Fxq "$setting" .config || { echo "Missing $setting"; exit 1; }
    done
    grep -Fxq '# CONFIG_RAMDISK_NO_COPY is not set' .config
    make ARCH=aarch64 CROSS_COMPILE=aarch64-linux-gnu- -j"$jobs"
) 2>&1 | tee "$out/loader-build.log"
mkdir "$out/loader"
cp "$stage/.config" "$out/loader/loader.config"
cp "$stage/uniLoader.o" "$out/loader/uniLoader.elf"
cp "$stage/uniLoader" "$out/loader/uniLoader.raw"
cp "$stage/configs/spyder_starlte_review_defconfig" "$out/loader/spyder_starlte_review_defconfig"
aarch64-linux-gnu-readelf -hSWlWs "$out/loader/uniLoader.elf" > "$out/loader/loader-elf.txt"
python3 "$repo/tools/starlte_boot_container.py" "$candidate" --reviewed-config "$candidate/../reviewed.config" --reference "$reference" --loader-elf "$out/loader/uniLoader.elf" --loader-binary "$out/loader/uniLoader.raw" --output "$out/review"

python3 "$repo/platform/boot/verify_loader_candidate.py" --repo "$repo" --elf "$out/loader/uniLoader.elf" --raw "$out/loader/uniLoader.raw" --container "$out/review/starlte-container-REVIEW-ONLY.bin" --report "$out/review/boot-container-review.json" --output "$out/review/platform-candidate.json"
# Keep the full binary, ELF and report as review artifacts, not flash releases.
