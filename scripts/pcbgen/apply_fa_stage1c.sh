#!/usr/bin/env bash
# FA stage 1c (DS-350 Addendum 7, DS-374): strip the wire-harness-era copper, then sync every FA board from its
# netlist with the retained placement (K, JL, JR, P layout) or route 1 (EL, O1, O3, O5). Rule files come from
# scripts/pcbgen/board_rules.py. KiCad 10.0.6 through scripts/kicad/run.sh only. Unvalidated drafts.
# Usage: apply_fa_stage1c.sh [OUT_DIR]   with OUT_DIR (inside the repository), copies of the tracked boards are
# processed there and the tracked boards are not touched.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT=${1:-}
BOARDS="osc-core osc-jack-left osc-jack-right osc-control osc-stage-optical osc-octave-1 osc-octave-3 osc-octave-5"
file_of() { if [ "$1" = osc-control ]; then echo boards/osc-control/osc-control-layout.kicad_pcb; else echo "boards/$1/$1.kicad_pcb"; fi; }
strip_args=(); sync_out=()
declare -A target
for b in $BOARDS; do
  src=$(file_of "$b")
  if [ -n "$OUT" ]; then mkdir -p "$OUT"; cp "$src" "$OUT/$b.kicad_pcb"; target[$b]="$OUT/$b.kicad_pcb"; else target[$b]="$src"; fi
done
for b in osc-core osc-jack-left osc-jack-right; do strip_args+=(--board-file "$b=${target[$b]}"); done
python3 scripts/pcbgen/board_rules.py --check
bash scripts/kicad/run.sh python3 scripts/pcbgen/strip_retained_copper.py "${strip_args[@]}"
for b in $BOARDS; do
  bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "${target[$b]}"
done
