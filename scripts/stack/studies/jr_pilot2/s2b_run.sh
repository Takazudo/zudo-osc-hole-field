#!/usr/bin/env bash
# JR pilot 2 stage 2b, pre-fan (brief Revision 3, DS-309), on the stage 2 board of PREP_DIR. Repository root.
# Edges of the complete native ratsnest after a refill (s0_edges.py) and the -12V In3.Cu fill (s2_islands.py), the
# pre-fan proposal (s2b_prefan.py), its application, the native DRC gate, the stage 2 critical copper check, the
# islands again (a -12V island the pre-fan cut off is joined, s2_join12.py), and the common base: board copy, hash, native open edges and SMD pin count (s0_counts.py).
# Usage: bash scripts/stack/studies/jr_pilot2/s2b_run.sh PREP_DIR BASE_DIR   Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
P=${1:?prep}; BASE=${2:?base}
[[ $P == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $P" >&2; exit 2; }
D=scripts/stack/studies/jr_pilot2; S=$P/stage2b; PY=${PY:-/home/user/venv312/bin/python}
PCB=$P/osc-jack-right.kicad_pcb
mkdir -p "$S"
cp -p "$P/stage2/board-stage2.kicad_pcb" "$PCB"
q() { grep -v 'Debug:' | tail -${1:-1}; }
bash scripts/kicad/run.sh python3 $D/s0_edges.py "$PCB" "$S/edges-stage2.json" refill 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-stage2.json" 2>&1 | q
$PY $D/s2b_prefan.py "$P/stage2/dump-6.json" "$S/edges-stage2.json" "$S/islands-stage2.json" $D/stage0.json "$S/prop-7-prefan.json" "$S/rec-7-prefan.json"
bash $D/s2_apply.sh "$P" "$S/prop-7-prefan.json" "$S/dump-7.json" "$BASE" 2>&1 | q
bash $D/s2_drc.sh "$P" "$S/drc-7" | tail -2
python3 -c "import json,sys; s=json.load(open('$S/drc-7/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
  || { echo "stage 2b: DRC errors or parity items" >&2; exit 1; }
$PY $D/s2_critical.py check "$S/dump-7.json" "$P/stage2/critical.json" "$S/critical-check.json" || { echo "stage 2b: stage 2 copper changed" >&2; exit 1; }
bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-7.json" 2>&1 | q
# A -12V fill island cut off by the pre-fan vias is joined as after classes 3 to 5 (prop-7j-join12).
if python3 -c "import json,sys; sys.exit(0 if json.load(open('$S/islands-7.json'))['needing_join'] else 1)"; then
  $PY $D/s2_join12.py "$S/dump-7.json" "$S/islands-7.json" "jr-pilot2-s2b-join12" "$S/prop-7j-join12.json" "$S/rec-7j-join12.json"
  cp -p "$S/dump-7.json" "$S/dump-7-before-join.json"
  bash $D/s2_apply.sh "$P" "$S/prop-7j-join12.json" "$S/dump-7.json" "$BASE" 2>&1 | q
  bash $D/s2_drc.sh "$P" "$S/drc-7j" | tail -2
  python3 -c "import json,sys; s=json.load(open('$S/drc-7j/drc-summary.json')); sys.exit(1 if s['rule_errors'] or s['schematic_parity_issues'] else 0)" \
    || { echo "stage 2b join: DRC errors or parity items" >&2; exit 1; }
  bash scripts/kicad/run.sh python3 $D/s2_islands.py "$PCB" "$S/islands-7j.json" 2>&1 | q
fi
mkdir -p "$S/critical-set"; cp -p "$P"/stage2/prop-*.json "$S"/prop-7*.json "$S/critical-set/"
$PY $D/s2_critical.py record "$S/dump-7.json" "$S/critical-set" "$S/critical-common.json"
cp -p "$PCB" "$S/board-common.kicad_pcb"
bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$S/board-common.kicad_pcb" "$S/ratsnest-common.json" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s0_counts.py "$S/counts-common.json" "$S/board-common.kicad_pcb" 2>&1 | q
bash scripts/kicad/run.sh python3 $D/s0_edges.py "$S/board-common.kicad_pcb" "$S/edges-common.json" refill 2>&1 | q
sha256sum "$S/board-common.kicad_pcb" "$P/osc-jack-right.kicad_dru" "$P/osc-jack-right.kicad_pro" > "$S/files.sha256"
cat "$S/files.sha256"
