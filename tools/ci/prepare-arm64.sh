#!/usr/bin/env bash
set -euo pipefail
test "$(uname -m)" = aarch64
sudo apt-get update
sudo apt-get install -y libsodium-dev libsdl2-dev libgl-dev libgles-dev libegl-dev fonts-dejavu-core libgl1-mesa-dri xvfb xauth e2fsprogs python3-pil python3-cryptography build-essential
if ! command -v node >/dev/null; then sudo apt-get install -y nodejs; fi
rustup toolchain install stable --profile minimal
rustc +stable --version
