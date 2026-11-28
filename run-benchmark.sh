#!/usr/bin/env bash
# Student entry point. Runs the verified suite; never starts a simulation by itself.
set -euo pipefail
SUITE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [ "${1-}" = "--check-host" ] && [ "$#" -eq 1 ]; then
    exec python3 -B "$SUITE_DIR/host_check.py"
fi
exec python3 -B "$SUITE_DIR/benchmark.py" "$@"
