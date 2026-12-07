#!/usr/bin/env bash
set -euo pipefail
cc -std=c11 -Wall -Wextra -Werror integration/activation-002/abi.c -o "$RUNNER_TEMP/device-abi"
"$RUNNER_TEMP/device-abi"
cargo +stable test --locked --manifest-path core/activation-002/Cargo.toml --all-targets
cargo +stable build --locked --manifest-path core/activation-002/Cargo.toml --release
cargo +stable test --locked --manifest-path core/activation-001/Cargo.toml --all-targets
cargo +stable build --locked --manifest-path core/activation-001/Cargo.toml --release --bins
