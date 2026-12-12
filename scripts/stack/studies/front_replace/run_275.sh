#!/usr/bin/env bash
# DS-275 territories for JL and JR (brief Revision 4 Method), on copies, behind the same switch as run_all.sh
# (FR_RUN=1; off by default). Records and checks the inputs, extracts each board (oracle), grows the territories,
# draws them and applies the round-1 gate. Placer rounds start only when the gate
# passes on the board; this script does not run them.
# Usage: FR_RUN=1 run_275.sh [OUT_DIR]   (default .circuit-cache/front-replace/run275)
set -euo pipefail
if [ "${FR_RUN:-0}" != 1 ]; then echo "front_replace: switch FR_RUN is off; nothing run"; exit 0; fi
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
S=scripts/stack/studies/front_replace
O=${1:-.circuit-cache/front-replace/run275}
PY=/home/user/venv312/bin/python
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$O"
$PY $S/inputs.py "$O/inputs.json"
for B in JL JR; do
  case $B in JL) PCB=boards/osc-jack-left/osc-jack-left.kicad_pcb ;; JR) PCB=boards/osc-jack-right/osc-jack-right.kicad_pcb ;; esac
  mkdir -p "$O/$B"
  bash scripts/kicad/run.sh python3 scripts/stack/studies/mc04_k_replace/extract_k.py $PCB "$O/$B/extract.json" | tail -1
  bash scripts/kicad/run.sh python3 scripts/stack/studies/front_evict/extract_rule_areas.py $PCB "$O/$B/rule-areas.json" | tail -1
done
pids=()
for B in JL JR; do
  ( $PY $S/terr_275.py $B "$O/$B/extract.json" "$O/$B/rule-areas.json" "$O/$B/territories.json" "$O/$B/labels" > "$O/$B/terr.log"
    python3 $S/draw_terr.py "$O/$B/territories.json" "$O/$B/labels" "$O/$B/territories.png" ) &
  pids+=($!)
done
for p in "${pids[@]}"; do wait $p; done
for B in JL JR; do
  cat "$O/$B/terr.log"
  $PY -c "import json,sys; g=json.load(open(sys.argv[1]))['gate']; print(sys.argv[2], 'round-1 gate', 'PASS' if g['pass'] else 'FAIL: STOP, the territories return to the design authority')" "$O/$B/territories.json" $B
done
echo "done $O"
