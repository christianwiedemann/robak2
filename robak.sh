#!/usr/bin/env bash
# robak.sh — Robak2 board management wrapper
set -euo pipefail
cd "$(dirname "$0")"
exec python3 scripts/robak.py "$@"
