#!/usr/bin/env bash
set -euo pipefail
cargo +stable test --locked --all-targets
cargo +stable test --locked --manifest-path core/rust-stage1/Cargo.toml --workspace --all-targets
cargo +stable build --locked --manifest-path core/rust-stage1/Cargo.toml --workspace --release
cargo +stable test --locked --manifest-path security/rust-stage2/Cargo.toml --all-targets
cargo +stable build --locked --manifest-path security/rust-stage2/Cargo.toml --release
cc -std=c11 -Wall -Wextra -Werror core/rust-stage3/tools/sdl_abi.c -o "$RUNNER_TEMP/sdl-abi"
"$RUNNER_TEMP/sdl-abi"
cargo +stable test --locked --manifest-path core/rust-stage3/Cargo.toml --all-features --all-targets
cargo +stable build --locked --manifest-path core/rust-stage3/Cargo.toml --features native-preview --release
cargo +stable test --locked --manifest-path updates/rust-stage4/Cargo.toml --all-targets
cargo +stable build --locked --manifest-path updates/rust-stage4/Cargo.toml --release
