#!/usr/bin/env bash
# Apply one stage 2 proposal to the preparation board in place (via a temporary input copy with its project file, so
# pcbnew keeps the net classes), check the project file is unchanged, then dump the board for the next class.
# Usage: bash scripts/stack/studies/jr_relief_guard/s2_apply.sh PREP_DIR PROPOSAL.json DUMP_OUT.json BASE_DIR
set -euo pipefail
cd "$(dirname "$0")/../../../.."
P=$1; PROP=$2; DUMP=$3; BASE=$4
[[ $P == .circuit-cache/jr-relief-guard/* && $BASE == .circuit-cache/jr-relief-guard/* ]] || { echo "refusing $P" >&2; exit 2; }
cp -p "$P/osc-jack-right.kicad_pcb" "$P/s2in.kicad_pcb"; cp -p "$P/osc-jack-right.kicad_pro" "$P/s2in.kicad_pro"
bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_apply.py "$P/s2in.kicad_pcb" "$PROP" --output "$P/osc-jack-right.kicad_pcb"
rm -f "$P/s2in.kicad_pcb" "$P/s2in.kicad_pro" "$P/s2in.kicad_prl"
cmp "$BASE/osc-jack-right.kicad_pro" "$P/osc-jack-right.kicad_pro"
cmp "$BASE/osc-jack-right.kicad_dru" "$P/osc-jack-right.kicad_dru"
bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$P/osc-jack-right.kicad_pcb" "$DUMP"
