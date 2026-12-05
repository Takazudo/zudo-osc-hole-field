#!/usr/bin/env bash
# Via-site census (DS-311): inputs check, oracle read of each seeded copy (scripts/kicad/run.sh), the host census per
# board, inputs check again. Writes <board>.svgz to PIC_DIR, the per-pin records <board>.json to PINS_DIR (kept out of
# the repository) and the oracle records to WORK_DIR; never writes a copy.
# Usage: bash scripts/stack/studies/via_site_census/run_census.sh PIC_DIR PINS_DIR WORK_DIR [JOBS]
# (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
OUT=${1:?pictures}; PINS=${2:?pins}; W=${3:?work}; J=${4:-4}
[[ $W == .circuit-cache/via-census-run/* ]] || { echo "refusing $W" >&2; exit 2; }
D=scripts/stack/studies/via_site_census; C=.circuit-cache; PY=${PY:-/home/user/venv312/bin/python}
[[ $PINS != scripts/* ]] || { echo "per-pin records stay out of the repository: $PINS" >&2; exit 2; }
mkdir -p "$OUT" "$PINS" "$W"
python3 $D/verify_inputs.py "$W/inputs-before.json"
declare -A NAME=([jr]=osc-jack-right [jl]=osc-jack-left [k]=osc-core [p]=osc-control [el]=osc-stage-optical)
declare -A SUF=([jr]=JR [jl]=JL [k]=K [p]=P [el]=EL)
for b in jr jl k p el; do
  n=${NAME[$b]}
  bash scripts/kicad/run.sh python3 $D/census_oracle.py "$C/via-census-$b/$n.kicad_pcb" "$W/oracle-$b.json" 2>&1 | grep -v 'Debug:' | tail -1
  extra=(); [[ $b == jr ]] && extra=(scripts/stack/studies/jr_pilot2/stage0.json)
  $PY $D/census.py $b ${SUF[$b]} "$W/oracle-$b.json" "$C/via-census-$b/$n.kicad_pro" "$C/via-census-$b/$n.kicad_dru" \
    design/boards/$n.json "$PINS/$b.json" "$OUT/$b.svgz" "$J" "${extra[@]}"
done
python3 $D/verify_inputs.py "$W/inputs-after.json"
