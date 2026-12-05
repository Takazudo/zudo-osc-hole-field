#!/usr/bin/env bash
# JR pilot 5 stage 0 (brief Revision 1, DS-315; as pilots 3 and 4): base and netlist checks. Seeds .circuit-cache/jr-pilot5-base/ (s0_seed.py),
# works on a copy in .circuit-cache/jr-pilot5-s0/; KiCad 10.0.6 through scripts/kicad/run.sh. No router runs.
# Usage: bash scripts/stack/studies/jr_pilot5/s0_run.sh START_COMMIT   (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
START=${1:?start commit}
PY=/home/user/venv312/bin/python
D=scripts/stack/studies/jr_pilot5
B=.circuit-cache/jr-pilot5-base; S0=.circuit-cache/jr-pilot5-s0; O=$S0/out; W=$S0/base
mkdir -p "$O"
python3 $D/s0_seed.py seed "$O/inputs-before.json"
rm -rf "$W"; cp -a "$B/." "$W/"
PCB=$W/osc-jack-right.kicad_pcb
bash scripts/kicad/run.sh kicad-cli sch export netlist --output "$O/osc-jack-right.net" "$W/osc-jack-right.kicad_sch"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$O/extract-k.json"
$PY scripts/stack/studies/front_replace/metrics.py "$PCB" "$O/extract-k.json" "$O/metrics.json"
bash $D/s2_drc.sh "$W" "$O/drc-base" | tail -2
bash scripts/kicad/run.sh python3 $D/s0_counts.py "$O/counts.json" "$PCB" 2>&1 | grep -v Debug | tail -1
R=scripts/stack/studies/jr_relief_analysis
bash scripts/kicad/run.sh python3 $D/s0_extras.py "$PCB" "$W/osc-jack-right.kicad_dru" $R/pins-6l.json $R/pins-8l.json "$O/extras.json" 2>&1 | grep -v Debug | tail -1
python3 $D/s0_seed.py check "$O/inputs-after.json"
$PY $D/s0_assemble.py "$O" "$START" $D/stage0.json
