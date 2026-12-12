#!/usr/bin/env bash
# DS-276 seats first, then patches, for JL and JR (brief Revision 5 method), on copies, behind the same switch as
# run_all.sh (FR_RUN=1; off by default). Records and checks the inputs; extracts each board, its rule areas and the
# other-face geometry of its movable parts (oracle); height classes; seats, bypass poses and patches; the picture; the
# round-1 gate. Placer rounds start only when the gate passes; this script does not run them.
# Usage: FR_RUN=1 run_276.sh [OUT_DIR]   (default .circuit-cache/front-replace/run276)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
O=${1:-.circuit-cache/front-replace/run276}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$O"
$PY $S/inputs.py "$O/inputs.json"
for B in JL JR; do
  case $B in JL) PCB=boards/osc-jack-left/osc-jack-left.kicad_pcb ;; JR) PCB=boards/osc-jack-right/osc-jack-right.kicad_pcb ;; esac
  mkdir -p "$O/$B"
  bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py $PCB "$O/$B/extract.json" | tail -1
  bash scripts/kicad/run.sh python3 scripts/stack/studies/front_evict/extract_rule_areas.py $PCB "$O/$B/rule-areas.json" | tail -1
  bash scripts/kicad/run.sh python3 $S/extract_flip_276.py $PCB "$O/$B/flip.json" | tail -1
  $PY $S/heights.py $B "$O/$B/extract.json" "$O/$B/heights.json"
done
pids=()
for B in JL JR; do
  ( $PY $S/seats_276.py $B "$O/$B/extract.json" "$O/$B/rule-areas.json" "$O/$B/heights.json" "$O/$B/flip.json" "$O/$B/seats.json" "$O/$B/labels" > "$O/$B/seats.log"
    python3 $S/draw_seats.py "$O/$B/seats.json" "$O/$B/labels" "$O/$B/seats.png" ) &
  pids+=($!)
done
for p in "${pids[@]}"; do wait $p; done
for B in JL JR; do
  cat "$O/$B/seats.log"
  $PY -c "import json,sys; g=json.load(open(sys.argv[1]))['gate']; print(sys.argv[2], 'round-1 gate', 'PASS' if g['pass'] else 'FAIL: STOP, returned to the design authority')" "$O/$B/seats.json" $B
done
echo "done $O"
