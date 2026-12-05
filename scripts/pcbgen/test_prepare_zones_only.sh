#!/usr/bin/env bash
# DS-326 regression: the plane step writes and normalises only its zones (prepare_zones_only_check.py, in the oracle).
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p .circuit-cache
bash scripts/kicad/run.sh python3 scripts/pcbgen/prepare_zones_only_check.py 2>&1 | sed -e '/^swig\/python/d' -e '/Debug: Adding duplicate image handler/d'
exit "${PIPESTATUS[0]}"
