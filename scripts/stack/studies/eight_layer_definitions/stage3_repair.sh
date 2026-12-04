#!/usr/bin/env bash
# DS-320 step 1: native DRC/ratsnest on K before and after repair_copper_duplicates.py, in K's own project folder.
# Run from the repository root through heavy-guard. KiCad only through scripts/kicad/run.sh. Unvalidated draft.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
study=scripts/stack/studies/eight_layer_definitions
work=.circuit-cache/el8-stage3
board=boards/osc-core/osc-core.kicad_pcb
mkdir -p "$work"
git checkout HEAD -- boards/osc-core
drc() { bash scripts/kicad/run.sh kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all -o "$1" "$board" | grep -E "Found|Saved" || true; }
echo "== K before repair"; drc "$work/k-repair-before-drc.json"
bash scripts/kicad/run.sh python3 "$study/rails_planes.py" "$board" --out "$work/k-repair-before-rails.json"
python3 scripts/pcbgen/repair_copper_duplicates.py "$board" --write --report "$work/k-repair.json"
echo "== K after repair"; drc "$work/k-repair-after-drc.json"
bash scripts/kicad/run.sh python3 "$study/rails_planes.py" "$board" --out "$work/k-repair-after-rails.json"
echo "== done"
