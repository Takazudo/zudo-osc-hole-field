#!/usr/bin/env bash
# JR pilot 2 stage 0, items 1 to 6 (brief Revision 2, DS-307). No edit to any base. Repository root; KiCad 10.0.6
# through scripts/kicad/run.sh. Seeds .circuit-cache/jr-pilot2-base/ and jr-pilot2-k/ (s0_seed.py), then works on a
# copy in .circuit-cache/jr-pilot2-s0/. The router is never run.
# Usage: bash scripts/stack/studies/jr_pilot2/s0_run.sh START_COMMIT
set -euo pipefail
cd "$(dirname "$0")/../../../.."
START=${1:?start commit}
PY=/home/user/venv312/bin/python
D=scripts/stack/studies/jr_pilot2
B=.circuit-cache/jr-pilot2-base; K=.circuit-cache/jr-pilot2-k
S0=.circuit-cache/jr-pilot2-s0; O=$S0/out; W=$S0/base
mkdir -p "$O"
python3 $D/s0_seed.py seed "$O/inputs-before.json"
rm -rf "$W"; cp -a "$B/." "$W/"
PCB=$W/osc-jack-right.kicad_pcb
bash scripts/kicad/run.sh kicad-cli sch export netlist --output "$O/osc-jack-right.net" "$W/osc-jack-right.kicad_sch"
bash scripts/kicad/run.sh python3 $D/s0_extract.py "$PCB" "$O/extract.json"
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$O/ratsnest-base.json"
bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py "$PCB" "$O/extract-k.json"
$PY scripts/stack/studies/front_replace/metrics.py "$PCB" "$O/extract-k.json" "$O/metrics.json"
bash scripts/kicad/run.sh python3 -c "
import sys,json;sys.path.insert(0,'.');from scripts.pcbgen.neckdown_areas import dru_text,SOURCE
src=json.loads(SOURCE.read_text());open('$O/neckdown-default-dru.txt','w').write(dru_text('pcbgen:osc-jack-right:neckdown',src['rule']))"
$PY $D/s0_analyze.py "$O/extract.json" "$O/ratsnest-base.json" "$O/metrics.json" "$O/neckdown-default-dru.txt" "$O/analysis.json"
bash $D/s2_drc.sh "$W" "$O/drc-base" | tail -2
bash scripts/kicad/run.sh python3 $D/s0_counts.py "$O/counts.json" "$PCB" "$K/osc-core.kicad_pcb"
bash scripts/kicad/run.sh python3 $D/s0_edges.py "$S0/p1/osc-jack-right.kicad_pcb" "$O/pilot1-edges.json"
python3 $D/s0_seed.py check "$O/inputs-after.json"
$PY $D/s0_assemble.py "$O" "$START" $D/stage0.json
