#!/usr/bin/env bash
# Build a NEW regular-file ext4 for review only, not for flashing. Native ARM64 runner.
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(uname -m) == aarch64 ]] || { echo 'Native ARM64 host required'; exit 1; }
out=${1:?Provide an absolute new output directory}
[[ "$out" = /* && ! -e "$out" ]] || exit 2
ctx=$(mktemp -d); cid=""
cleanup(){ [[ -z "$cid" ]] || docker rm "$cid" >/dev/null || true; rm -rf "$ctx"; }
trap cleanup EXIT
mkdir "$ctx/bin"
install -m755 core/rust-stage1/target/release/spyder-native-runtime "$ctx/bin/"
install -m755 core/rust-stage3/target/release/spyder-experience-preview "$ctx/bin/"
install -m755 updates/rust-stage4/target/release/spyder-update-review "$ctx/bin/"
cp integration/major-stage4/Dockerfile "$ctx/"
cp platform/boot/native-008/rootfs/package.py "$ctx/"
cp integration/major-stage4/REVIEW-ONLY.txt "$ctx/"
/usr/bin/python3 updates/rust-stage4/tools/fixture.py "$ctx/fixture"
# Native docker builder sees the locally loaded base; no external base-tag substitution.
docker buildx build --builder default --platform linux/arm64 --target smoke --load -t spyder-stage4-base:local -f core/hardware-028/Dockerfile .
docker buildx build --builder default --platform linux/arm64 --target packer --load -t spyder-stage4-packer:local "$ctx"
cid=$(docker create spyder-stage4-packer:local)
mkdir "$out"
docker cp "$cid:/out/." "$out/"
/usr/bin/python3 integration/major-stage4/verify-image.py "$out" "$ctx/bin"
