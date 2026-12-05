#!/usr/bin/env bash
# Idempotent demo seed — safe to run repeatedly, never starts the server.
set -euo pipefail
cd "$(dirname "$0")/.."
exec "${PYTHON:-python3}" -m folioview.seed
