#!/usr/bin/env bash
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
if [[ $# -ne 0 ]]; then echo 'Usage: bash boot/virt/build.sh' >&2; exit 2; fi
command -v docker >/dev/null || { echo 'Docker with ARM64 buildx support required' >&2; exit 2; }
mkdir -p "$repo/dist"
out="$repo/dist/virt-arm64"
[[ ! -e "$out" ]] || { echo "Output already exists: $out; move it aside first." >&2; exit 2; }
stage=$(mktemp -d "$repo/dist/.virt-build.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
docker buildx build --platform linux/arm64 --file "$repo/rootfs/Dockerfile" --target artifacts --output "type=local,dest=$stage" "$repo"
python3 "$repo/boot/virt/run.py" --verify-only "$stage"
mv -- "$stage" "$out"
printf 'Generic VM artifacts: %s\n' "$out"
