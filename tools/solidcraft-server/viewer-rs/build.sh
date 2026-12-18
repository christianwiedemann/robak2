#!/usr/bin/env bash
# Baut die 3D-Ansicht neu nach ../vendor (nur nötig, wenn src/lib.rs geändert wurde).
# Braucht: rustup target add wasm32-unknown-unknown && cargo install wasm-bindgen-cli --version 0.2.100
set -euo pipefail
cd "$(dirname "$0")"
cargo build --release --target wasm32-unknown-unknown
wasm-bindgen --target web --no-typescript --out-dir ../vendor target/wasm32-unknown-unknown/release/solidcraft_viewer.wasm
